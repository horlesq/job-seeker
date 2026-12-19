"""The daily run: fetch -> keep new -> filter -> score -> draft -> notify. One run at a time."""
import datetime as dt
import json
import re
import threading
import time
import traceback
import unicodedata

from . import ai, config, db, notify, scoring
from .sources import ALL, client

_lock = threading.Lock()
on_finish = []   # callbacks(counts) after each run (the desktop tray uses it for notifications)
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}', re.I)
SKIP_EMAIL = re.compile(r'noreply|no-reply|donotreply|example\.|privacy|gdpr|abuse|unsubscribe|\.(png|jpg|gif|svg)$', re.I)


def running():
    return _lock.locked()


def start(trigger='manual'):
    """Start a run in the background. False if one is already running."""
    if _lock.locked():
        return False
    threading.Thread(target=run, args=(trigger,), daemon=True).start()
    return True


def run(trigger='schedule'):
    if not _lock.acquire(blocking=False):
        return None
    run_id = db.run('INSERT INTO runs(trigger) VALUES(?)', (trigger,)).lastrowid
    lines, counts = [], {'fetched': 0, 'new': 0, 'filtered': 0, 'scored': 0, 'matches': 0, 'drafted': 0, 'errors': 0}

    def log(msg):
        lines.append(f'{time.strftime("%H:%M:%S")} {msg}')
        db.run('UPDATE runs SET log=?, counts=? WHERE id=?', ('\n'.join(lines), json.dumps(counts), run_id))

    status = 'ok'
    try:
        s = config.load()
        fetch_all(s, log, counts)
        prefilter(s, log, counts)
        ok, why = config.ai_ready(s)
        if ok:
            scoring.summarize_resumes(s, log)
            score_new(s, log, counts)
            draft_matches(s, log, counts)
        else:
            log(f'AI not set up, skipped scoring: {why}')
        notify.digest(s, log)
    except Exception as e:
        status = 'error'
        log(f'run failed: {e.__class__.__name__}: {e}')
        traceback.print_exc()
    finally:
        db.run("UPDATE runs SET status=?, finished=datetime('now', 'localtime'), counts=?, log=? WHERE id=?",
               (status, json.dumps(counts), '\n'.join(lines), run_id))
        _lock.release()
        for cb in list(on_finish):
            try:
                cb(counts)
            except Exception:
                traceback.print_exc()
    return run_id


# ---------- fetch ----------

def _norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def fetch_all(s, log, counts):
    last = db.kv_get('source_last_fetch', {})
    now = time.time()
    with client() as http:
        for key, src in ALL.items():
            cfg = s['sources'].get(key, {})
            if not cfg.get('enabled'):
                continue
            missing = [n for n in src.needs if not cfg.get(n)]
            if missing:
                log(f'{src.label}: skipped, missing {", ".join(missing)}')
                continue
            if now - last.get(key, 0) < src.min_hours * 3600:
                log(f'{src.label}: skipped, fetched less than {src.min_hours} h ago (the board\'s limit)')
                continue
            try:
                jobs = src.fetch(cfg, s['search'], http)
            except Exception as e:
                counts['errors'] += 1
                log(f'{src.label}: failed: {e.__class__.__name__}: {str(e)[:200]}')
                continue
            last[key] = now
            new = 0
            for j in jobs:
                if not j.title or not j.url:
                    continue
                fp = f'{_norm(j.company)}|{_norm(j.title)}'
                uid = f'{j.source}:{j.external_id}'
                if db.one("SELECT 1 FROM jobs WHERE uid=? OR (fingerprint=? AND fingerprint != '|')", (uid, fp)):
                    continue
                db.run('INSERT INTO jobs(uid, fingerprint, source, title, company, location, remote, url, description, salary, salary_min, salary_max, posted, tags, contact_email) '
                       'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (uid, fp, j.source, j.title.strip()[:300], j.company.strip()[:200], (j.location or '').strip()[:300],
                        None if j.remote is None else int(bool(j.remote)), j.url, j.description[:60000], (j.salary or '')[:120],
                        _num(j.salary_min), _num(j.salary_max), j.posted, json.dumps([t for t in j.tags if t][:20]), contact_email(j.description)))
                new += 1
            counts['fetched'] += len(jobs)
            counts['new'] += new
            log(f'{src.label}: {len(jobs)} jobs, {new} new')
    db.kv_set('source_last_fetch', last)


def _num(v):
    try:
        return float(v) if v not in (None, '') else None
    except (TypeError, ValueError):
        return None


def contact_email(text):
    for m in EMAIL.finditer(text or ''):
        if not SKIP_EMAIL.search(m.group(0)):
            return m.group(0)
    return ''


# ---------- filter ----------

def fold(text):
    """Lower case without accents, so București matches Bucuresti and Zürich matches Zurich."""
    return ''.join(c for c in unicodedata.normalize('NFKD', (text or '').lower()) if not unicodedata.combining(c))


def _has(text, word):
    w = re.escape(fold(word).strip())
    return bool(w) and re.search(rf'(?<![a-z0-9]){w}(?![a-z0-9])', text) is not None


def filter_reason(s, job):
    """Why a job is dropped before the AI sees it, or '' to keep it. Cheap rules only."""
    se, p = s['search'], s['profile']
    title = fold(job['title'])
    body = title + '\n' + fold(job['description']) + '\n' + fold(' '.join(json.loads(job['tags'] or '[]')))
    if job['posted'] and se.get('max_age_days'):
        try:
            posted = dt.datetime.fromisoformat(job['posted'].replace('Z', '+00:00'))
            if posted.tzinfo is None:
                posted = posted.replace(tzinfo=dt.timezone.utc)
            if (dt.datetime.now(dt.timezone.utc) - posted).days > int(se['max_age_days']):
                return f'older than {se["max_age_days"]} days'
        except ValueError:
            pass
    for w in se.get('exclude') or []:
        if _has(title, w):
            return f'title has "{w}"'
    kws = se.get('keywords') or []
    if kws and not any(_has(body, k) for k in kws):
        return 'none of your keywords'
    remote = job['remote'] == 1 or (job['remote'] is None and bool(re.search(r'\bremote\b|\banywhere\b', (job['location'] or '').lower())))
    if p.get('remote') == 'remote_only' and job['remote'] == 0:
        return 'not remote'
    if p.get('remote') == 'remote_only' and not remote and job['remote'] is None and job['location']:
        return 'not remote'
    locs = [fold(l).strip() for l in se.get('locations') or [] if l.strip()]
    if p.get('remote') == 'remote_or_local' and locs and not remote and job['location']:
        if not any(l in fold(job['location']) for l in locs):
            return 'on-site outside your locations'
    try:
        min_sal = float(se.get('min_salary') or 0)
    except (TypeError, ValueError):
        min_sal = 0
    top = job['salary_max'] or job['salary_min']
    if min_sal and top and top < min_sal and top > 1000:   # tiny numbers are hourly or monthly; let the AI judge those
        return 'salary below your minimum'
    return ''


def prefilter(s, log, counts):
    n = 0
    for j in db.rows("SELECT * FROM jobs WHERE stage='new'"):
        why = filter_reason(s, j)
        if why:
            db.run("UPDATE jobs SET stage='filtered', filter_reason=? WHERE id=?", (why, j['id']))
            n += 1
    counts['filtered'] = n
    left = db.one("SELECT COUNT(*) c FROM jobs WHERE stage='new'")['c']
    log(f'filter: {n} dropped by your rules, {left} waiting for scoring')


def refilter():
    """Settings changed: put filtered jobs back through the rules (cheap, no AI)."""
    s = config.load()
    db.run("UPDATE jobs SET stage='new', filter_reason='' WHERE stage='filtered'")
    prefilter(s, lambda m: None, {})


# ---------- AI ----------

def score_new(s, log, counts):
    cap = int(s['pipeline'].get('max_score_per_run') or 60)
    jobs = db.rows("SELECT * FROM jobs WHERE stage='new' ORDER BY COALESCE(posted, fetched) DESC LIMIT ?", (cap,))
    if not jobs:
        return
    system = scoring.score_system(s)
    log(f'scoring {len(jobs)} jobs')
    size = 1 if s['ai']['provider'] in ('ollama', 'custom') else scoring.BATCH   # small local models handle one job at a time better
    for b in range(0, len(jobs), size):
        batch = jobs[b:b + size]
        try:
            res = scoring.score_batch(s, batch, system)
        except ai.AIError as e:
            counts['errors'] += 1
            log(f'scoring stopped: {e}')
            return
        except Exception as e:   # one malformed answer should not end the run
            counts['errors'] += 1
            log(f'scoring batch skipped: {e.__class__.__name__}: {str(e)[:160]}')
            continue
        if not res:
            log(f'a scoring answer had no usable scores ({len(batch)} jobs wait for the next run); small local models often do this, a stronger model fixes it')
        for j in batch:
            r = res.get(j['id'])
            if not r:
                continue  # the model skipped it: stays "new" for the next run
            db.run("UPDATE jobs SET stage='scored', score=?, reason=?, checks=?, resume_id=?, error='' WHERE id=?",
                   (r['score'], r['reason'], json.dumps(r['checks']), r['resume_id'], j['id']))
            counts['scored'] += 1
            if r['score'] >= int(s['pipeline'].get('draft_min_score') or 7):
                counts['matches'] += 1
    log(f'scored {counts["scored"]}, {counts["matches"]} matches')


def draft_job(s, job_id):
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    subject, email, letter = scoring.draft(s, j)
    db.run("UPDATE jobs SET draft_subject=?, draft_email=?, draft_letter=?, drafted=datetime('now') WHERE id=?", (subject, email, letter, job_id))


def tailor_job(s, job_id):
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    text, changes, gaps = scoring.tailor(s, j)
    db.run("UPDATE jobs SET tailored_text=?, tailor_notes=?, tailored=datetime('now') WHERE id=?",
           (text, json.dumps({'changes': changes, 'gaps': gaps}), job_id))


def draft_matches(s, log, counts):
    p = s['pipeline']
    cap = int(p['max_drafts_per_run'] if p.get('max_drafts_per_run') is not None else 10)
    if cap <= 0:   # 0 = drafts only on request
        return
    jobs = db.rows("SELECT id, title, company FROM jobs WHERE stage='scored' AND score>=? AND drafted IS NULL AND user_status != 'dismissed' "
                   "ORDER BY score DESC, id DESC LIMIT ?", (int(p['draft_min_score'] if p.get('draft_min_score') is not None else 7), cap))
    for j in jobs:
        try:
            draft_job(s, j['id'])
            counts['drafted'] += 1
        except ai.AIError as e:
            counts['errors'] += 1
            log(f'draft failed for {j["title"]} at {j["company"]}: {e}')
            break
    if jobs:
        log(f'wrote {counts["drafted"]} drafts')
