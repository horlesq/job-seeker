"""Web app: setup wizard, matches, job detail with drafts, settings, run history."""
import base64
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import ai, config, db, export, notify, pipeline, resume, scheduler, updates
from .version import __version__
from .sources import ALL, GROUPS

HERE = Path(__file__).parent
STEPS = [('profile', 'You'), ('search', 'Search'), ('ai', 'AI'), ('sources', 'Sources'), ('alerts', 'Alerts')]
TABS = [('matches', 'Matches'), ('review', 'Below threshold'), ('saved', 'Saved'), ('applied', 'Applied'), ('queue', 'Waiting'), ('filtered', 'Filtered out'), ('dismissed', 'Dismissed')]
PASSWORD = os.environ.get('APP_PASSWORD', '')
DESKTOP = os.environ.get('JOB_SEEKER_DESKTOP') == '1'


@asynccontextmanager
async def lifespan(app):
    db.init()
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/static', StaticFiles(directory=HERE / 'static'), name='static')
tpl = Jinja2Templates(directory=HERE / 'templates')
tpl.env.filters['fromjson'] = lambda s: json.loads(s or '[]')
tpl.env.filters['day'] = lambda s: (s or '')[:10]


LOCAL_HOSTS = {'localhost', '127.0.0.1', '[::1]'}


def _host_name(host):
    """The host part of a Host header, without the port: 'localhost:8484' -> 'localhost', '[::1]:8484' -> '[::1]'."""
    host = (host or '').strip().lower()
    if host.startswith('['):
        return host[:host.find(']') + 1] if ']' in host else host
    return host.rsplit(':', 1)[0]


def allowed_hosts():
    """Addresses the app answers on: this computer, plus ALLOWED_HOSTS and the app's own address from Settings → Alerts."""
    out = set(LOCAL_HOSTS)
    out |= {x.strip().lower() for x in os.environ.get('ALLOWED_HOSTS', '').split(',') if x.strip()}
    for url in (os.environ.get('JOB_SEEKER_APP_URL', ''), config.load()['notify'].get('app_url', '')):
        name = urlparse(url).hostname
        if name:
            out.add(f'[{name}]' if ':' in name else name.lower())
    return out


@app.middleware('http')
async def guard(request: Request, call_next):
    # optional password (APP_PASSWORD) for when the app is reachable beyond localhost
    if PASSWORD and not request.url.path.startswith('/static'):
        ok = False
        h = request.headers.get('authorization', '')
        if h.startswith('Basic '):
            try:
                _, _, pw = base64.b64decode(h[6:]).decode().partition(':')
                ok = secrets.compare_digest(pw, PASSWORD)
            except Exception:
                ok = False
        if not ok:
            return PlainTextResponse('Password required', status_code=401, headers={'WWW-Authenticate': 'Basic realm="job-seeker"'})
    # Without a password, answer only on known addresses. A website can point its own domain at 127.0.0.1 (DNS rebinding)
    # and would otherwise be able to read this app; its requests carry its own domain in the Host header.
    if not PASSWORD and not request.url.path.startswith('/static'):
        hosts = allowed_hosts()
        name = _host_name(request.headers.get('host'))
        if '*' not in hosts and name not in hosts:
            return PlainTextResponse(f'Job Seeker does not answer on "{name}". Open it at http://127.0.0.1:{request.url.port or 8484}. '
                                     'On a server, add this address to ALLOWED_HOSTS or set APP_PASSWORD.', status_code=400)
    # cross-site form posts: refuse writes from another site
    if request.method == 'POST':
        origin = request.headers.get('origin')
        if origin and urlparse(origin).netloc != request.headers.get('host'):
            return PlainTextResponse('Cross-site request refused', status_code=403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return PlainTextResponse('Cross-site request refused', status_code=403)
    return await call_next(request)


def page(request, name, **ctx):
    s = config.load()
    ok, why = config.ai_ready(s)
    last = db.one('SELECT * FROM runs ORDER BY id DESC LIMIT 1')
    return tpl.TemplateResponse(request, name, {'s': s, 'ai_ok': ok, 'ai_why': why, 'last_run': last, 'running': pipeline.running(),
                                                'providers': config.PROVIDERS, 'sources': ALL, 'groups': GROUPS, 'steps': STEPS,
                                                'next_run': scheduler.next_run(), 'env_locked': config.env_locked, 'desktop': DESKTOP,
                                                'version': __version__, 'update': updates.available() if s['updates']['check'] else None,
                                                'update_kind': updates.kind(), 'key_providers': config.key_providers(s), **ctx})


def lines(v):
    return [x.strip() for x in (v or '').replace(',', '\n').split('\n') if x.strip()]


def back(url, msg=None, kind='ok'):
    if msg:
        url += ('&' if '?' in url else '?') + f'msg={quote(msg)}&kind={kind}'
    return RedirectResponse(url, status_code=303)


# ---------- pages ----------

@app.get('/', response_class=HTMLResponse)
def home():
    return RedirectResponse('/matches' if config.load()['setup_done'] else '/setup/profile', status_code=303)


@app.get('/setup/{step}', response_class=HTMLResponse)
def setup(request: Request, step: str):
    if step not in dict(STEPS):
        return RedirectResponse('/setup/profile', status_code=303)
    return page(request, 'setup.html', step=step, mode='setup', resumes=db.rows('SELECT id, name, filename, length(text) n, created FROM resumes ORDER BY id'))


@app.get('/settings', response_class=HTMLResponse)
def settings_page(request: Request, tab: str = 'profile'):
    if tab not in dict(STEPS) and tab != 'schedule':
        tab = 'profile'
    autostart_on = False
    if DESKTOP and tab == 'schedule':
        from . import autostart
        autostart_on = autostart.is_enabled()
    return page(request, 'settings.html', step=tab, mode='settings', autostart_on=autostart_on, resumes=db.rows('SELECT id, name, filename, length(text) n, created FROM resumes ORDER BY id'))


def tab_query(tab, s):
    t = config.threshold(s)
    return {
        'matches': ("stage='scored' AND score>=? AND user_status IN ('', 'saved')", (t,), 'score DESC, id DESC'),
        'review': ("stage='scored' AND score<? AND user_status=''", (t,), 'score DESC, id DESC'),
        'saved': ("user_status='saved'", (), 'score DESC, id DESC'),
        'applied': ("user_status='applied'", (), 'id DESC'),
        'queue': ("stage='new'", (), 'COALESCE(posted, fetched) DESC'),
        'filtered': ("stage='filtered'", (), 'id DESC'),
        'dismissed': ("user_status='dismissed'", (), 'id DESC'),
    }[tab]


@app.get('/matches', response_class=HTMLResponse)
def matches(request: Request, tab: str = 'matches', q: str = '', limit: int = 100):
    s = config.load()
    if not s['setup_done']:
        return RedirectResponse('/setup/profile', status_code=303)
    tab = tab if tab in dict(TABS) else 'matches'
    where, args, order = tab_query(tab, s)
    if q.strip():
        where += ' AND (title LIKE ? OR company LIKE ? OR location LIKE ?)'
        args = (*args, *[f'%{q.strip()}%'] * 3)
    jobs = db.rows(f'SELECT id, title, company, location, remote, source, url, salary, posted, fetched, stage, filter_reason, score, reason, '
                   f'drafted, tailored, user_status FROM jobs WHERE {where} ORDER BY {order} LIMIT ?', (*args, min(limit, 500)))
    counts = {k: db.one(f'SELECT COUNT(*) c FROM jobs WHERE {w}', a)['c'] for k, (w, a, _) in ((k, tab_query(k, s)) for k, _ in TABS)}
    return page(request, 'matches.html', tab=tab, tabs=TABS, jobs=jobs, counts=counts, q=q, limit=limit,
                total=db.one('SELECT COUNT(*) c FROM jobs')['c'])


@app.get('/jobs/{job_id}', response_class=HTMLResponse)
def job_page(request: Request, job_id: int):
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    if not j:
        return back('/matches', 'That job no longer exists.', 'err')
    r = db.one('SELECT name FROM resumes WHERE id=?', (j['resume_id'],)) if j['resume_id'] else None
    mailto = ''
    if j['contact_email'] and j['draft_email']:
        mailto = f"mailto:{j['contact_email']}?subject={quote(j['draft_subject'])}&body={quote(j['draft_email'])}"
    view = 'resume' if request.query_params.get('view') == 'resume' else 'draft'
    notes = json.loads(j['tailor_notes'] or '{}')
    original = db.one('SELECT id, text FROM resumes WHERE id=?', (j['resume_id'],)) if j['resume_id'] else None
    original = original or db.one('SELECT id, text FROM resumes ORDER BY id LIMIT 1')
    unknown = export.unknown_numbers(j['tailored_text'], original['text']) if j['tailored_text'] and original else []
    return page(request, 'job.html', j=j, resume_name=r['name'] if r else '', mailto=mailto, src=ALL.get(j['source']), view=view,
                changes=notes.get('changes', []), gaps=notes.get('gaps', []), unknown=unknown, original_id=original['id'] if original else None)


@app.get('/runs', response_class=HTMLResponse)
def runs_page(request: Request):
    return page(request, 'runs.html', runs=db.rows('SELECT * FROM runs ORDER BY id DESC LIMIT 30'))


@app.get('/runs/status')
def run_status():
    r = db.one('SELECT id, status, counts, log FROM runs ORDER BY id DESC LIMIT 1')
    return JSONResponse({'running': pipeline.running(), 'run': dict(r) if r else None})


# ---------- saving settings ----------

def _next(mode, step):
    if mode != 'setup':
        return f'/settings?tab={step}'
    names = [k for k, _ in STEPS]
    i = names.index(step)
    return f'/setup/{names[i + 1]}' if i + 1 < len(names) else '/setup/finish'


@app.post('/save/profile')
async def save_profile(request: Request):
    f = await request.form()
    config.save('profile', {k: str(f.get(k, '')).strip() for k in ('name', 'about', 'location', 'remote', 'languages', 'experience', 'avoid', 'draft_notes')})
    if f.get('mode') == 'setup' and not db.one('SELECT 1 FROM resumes'):
        return back('/setup/profile', 'Saved. Add at least one resume before you continue: scoring and drafts are based on it.', 'err')
    return back(_next(f.get('mode'), 'profile'), None if f.get('mode') == 'setup' else 'Profile saved.')


@app.post('/save/search')
async def save_search(request: Request):
    f = await request.form()
    try:
        min_salary = int(float(f.get('min_salary') or 0))
        age = max(1, min(90, int(f.get('max_age_days') or 21)))
    except ValueError:
        return back(f"/{'setup/search' if f.get('mode') == 'setup' else 'settings?tab=search'}", 'Salary and age must be numbers.', 'err')
    config.save('search', {'keywords': lines(f.get('keywords')), 'exclude': lines(f.get('exclude')), 'locations': lines(f.get('locations')),
                           'min_salary': min_salary, 'max_age_days': age})
    if config.load()['setup_done']:
        pipeline.refilter()
    return back(_next(f.get('mode'), 'search'), None if f.get('mode') == 'setup' else 'Search saved. Filtered jobs were checked again against the new rules.')


@app.post('/save/ai')
async def save_ai(request: Request):
    f = await request.form()
    provider = f.get('provider') if f.get('provider') in config.PROVIDERS else 'anthropic'
    config.save_ai({'provider': provider, 'base_url': str(f.get('base_url', '')).strip(),
                    'score_model': str(f.get('score_model', '')).strip(), 'draft_model': str(f.get('draft_model', '')).strip()},
                   str(f.get('api_key', '')).strip())
    if f.get('action') == 'test':
        ok, msg = ai.test()
        return back(f"/{'setup/ai' if f.get('mode') == 'setup' else 'settings?tab=ai'}", msg, 'ok' if ok else 'err')
    return back(_next(f.get('mode'), 'ai'), None if f.get('mode') == 'setup' else 'AI settings saved.')


@app.post('/save/sources')
async def save_sources(request: Request):
    f = await request.form()
    out = {}
    for key, src in ALL.items():
        cfg = {'enabled': f.get(f'{key}.enabled') == 'on'}
        for name, _, kind in src.fields:
            v = f.get(f'{key}.{name}', '')
            cfg[name] = lines(v) if kind == 'list' else str(v).strip()
            if kind == 'list':
                cfg[name] = [x.strip('/').split('/')[-1] for x in cfg[name]]   # accept pasted careers-page URLs
        out[key] = cfg
    config.save('sources', out)
    return back(_next(f.get('mode'), 'sources'), None if f.get('mode') == 'setup' else 'Sources saved.')


@app.post('/save/alerts')
async def save_alerts(request: Request):
    f = await request.form()
    try:
        port, min_score = int(f.get('email.port') or 587), max(0, min(10, int(f.get('min_score') or 7)))
    except ValueError:
        return back('/settings?tab=alerts', 'Port and score must be numbers.', 'err')
    config.save('notify', {
        'app_url': str(f.get('app_url', '')).strip() or 'http://localhost:8484', 'min_score': min_score,
        'email': {'enabled': f.get('email.enabled') == 'on', 'host': f.get('email.host', '').strip(), 'port': port, 'user': f.get('email.user', '').strip(),
                  'password': f.get('email.password', ''), 'from': f.get('email.from', '').strip(), 'to': f.get('email.to', '').strip(),
                  'security': f.get('email.security') if f.get('email.security') in ('starttls', 'ssl', 'none') else 'starttls'},
        'telegram': {'enabled': f.get('telegram.enabled') == 'on', 'token': f.get('telegram.token', '').strip(), 'chat_id': f.get('telegram.chat_id', '').strip()},
    })
    where = '/setup/alerts' if f.get('mode') == 'setup' else '/settings?tab=alerts'
    if f.get('action') in ('test_email', 'test_telegram'):
        s = config.load()
        try:
            (notify.send_email if f.get('action') == 'test_email' else notify.send_telegram)(s['notify'], [], test=True)
            return back(where, 'Test message sent. Check your inbox or chat.')
        except Exception as e:
            return back(where, f'Sending failed: {e.__class__.__name__}: {str(e)[:200]}', 'err')
    return back(_next(f.get('mode'), 'alerts'), None if f.get('mode') == 'setup' else 'Alerts saved.')


@app.post('/save/schedule')
async def save_schedule(request: Request):
    f = await request.form()
    try:
        vals = {'schedule': f.get('schedule') == 'on', 'run_time': f.get('run_time') or '08:00',
                'max_score_per_run': max(1, min(500, int(f.get('max_score_per_run') or 60))),
                'draft_min_score': max(0, min(10, int(f.get('draft_min_score') or 7))),
                'max_drafts_per_run': max(0, min(100, int(f.get('max_drafts_per_run') or 10)))}
        h, m = vals['run_time'].split(':')
        assert 0 <= int(h) < 24 and 0 <= int(m) < 60
    except (ValueError, AssertionError):
        return back('/settings?tab=schedule', 'Check the numbers and the time (HH:MM).', 'err')
    config.save('pipeline', vals)
    config.save('updates', {'check': f.get('updates') == 'on'})
    scheduler.reschedule()
    if DESKTOP:
        from . import autostart
        try:
            (autostart.enable if f.get('autostart') == 'on' else autostart.disable)()
        except OSError as e:
            return back('/settings?tab=schedule', f'Schedule saved, but start-at-login could not be changed: {e}', 'err')
    return back('/settings?tab=schedule', 'Schedule saved.')


@app.get('/setup/finish', response_class=HTMLResponse)
def finish(request: Request):
    return page(request, 'finish.html', mode='setup', step='finish')


@app.post('/setup/finish')
def finish_post():
    config.mark_setup_done()
    pipeline.start('first run')
    return back('/runs', 'Setup done. Your first search is running.')


# ---------- resumes ----------

@app.post('/resumes')
async def add_resume(mode: str = Form('settings'), name: str = Form(''), text: str = Form(''), file: UploadFile | None = File(None)):
    where = '/setup/profile' if mode == 'setup' else '/settings?tab=profile'
    try:
        if file is not None and file.filename:
            body = resume.extract(file.filename, await file.read())
            fname = file.filename
        elif len(text.strip()) >= 200:
            body, fname = text.strip(), ''
        else:
            return back(where, 'Choose a file, or paste at least a few lines of resume text.', 'err')
    except resume.ResumeError as e:
        return back(where, str(e), 'err')
    label = name.strip() or (Path(fname).stem if fname else f'Resume {db.one("SELECT COUNT(*)+1 c FROM resumes")["c"]}')
    db.run('INSERT INTO resumes(name, filename, text) VALUES(?,?,?)', (label[:80], fname, body))
    return back(where, f'Added resume "{label}" ({len(body.split())} words).')


@app.post('/resumes/{rid}/delete')
def delete_resume(rid: int, mode: str = Form('settings')):
    db.run('DELETE FROM resumes WHERE id=?', (rid,))
    db.run('UPDATE jobs SET resume_id=NULL WHERE resume_id=?', (rid,))
    return back('/setup/profile' if mode == 'setup' else '/settings?tab=profile', 'Resume removed.')


@app.get('/resumes/{rid}', response_class=PlainTextResponse)
def resume_text(rid: int):
    r = db.one('SELECT text FROM resumes WHERE id=?', (rid,))
    return r['text'] if r else 'not found'


# ---------- actions ----------

@app.post('/run')
def run_now(request: Request):
    started = pipeline.start('manual')
    return back('/runs', 'Search started.' if started else 'A search is already running.', 'ok' if started else 'err')


@app.post('/jobs/{job_id}/status')
def set_status(job_id: int, status: str = Form(...), back_to: str = Form('')):
    if status not in ('', 'saved', 'applied', 'dismissed'):
        status = ''
    db.run('UPDATE jobs SET user_status=? WHERE id=?', (status, job_id))
    target = back_to if back_to.startswith('/') and not back_to.startswith('//') else f'/jobs/{job_id}'
    return RedirectResponse(target, status_code=303)


@app.post('/jobs/{job_id}/draft')
def make_draft(job_id: int):
    try:
        pipeline.draft_job(config.load(), job_id)
        return back(f'/jobs/{job_id}', 'Draft written. Read it before you send it.')
    except ai.AIError as e:
        return back(f'/jobs/{job_id}', str(e), 'err')


@app.post('/jobs/{job_id}/score')
def rescore(job_id: int):
    s = config.load()
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    from . import scoring
    try:
        r = scoring.score_batch(s, [j], scoring.score_system(s)).get(job_id)
    except ai.AIError as e:
        return back(f'/jobs/{job_id}', str(e), 'err')
    if not r:
        return back(f'/jobs/{job_id}', 'The model did not score this job. Try again.', 'err')
    db.run("UPDATE jobs SET stage='scored', score=?, reason=?, checks=?, resume_id=?, filter_reason='' WHERE id=?",
           (r['score'], r['reason'], json.dumps(r['checks']), r['resume_id'], job_id))
    return back(f'/jobs/{job_id}', f'Scored {r["score"]}/10.')


@app.post('/jobs/{job_id}/save-draft')
def save_draft(job_id: int, subject: str = Form(''), email: str = Form(''), letter: str = Form(''), contact: str = Form(''), fmt: str = Form('')):
    """Save the edited draft; with fmt=docx|pdf also download the cover letter."""
    db.run("UPDATE jobs SET draft_subject=?, draft_email=?, draft_letter=?, contact_email=?, drafted=COALESCE(drafted, datetime('now')) WHERE id=?",
           (subject.strip(), email.strip(), letter.strip(), contact.strip(), job_id))
    if fmt not in ('docx', 'pdf'):
        return back(f'/jobs/{job_id}', 'Draft saved.')
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    name = config.load()['profile']['name']
    text = export.letter_text(name, letter)
    return _download(export.to_pdf(text, letter=True) if fmt == 'pdf' else export.to_docx(text), fmt, export.filename(name, j, fmt, 'cover-letter'))


def _download(data, fmt, name):
    mime = 'application/pdf' if fmt == 'pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return Response(data, media_type=mime, headers={'Content-Disposition': f'attachment; filename="{name}"'})


@app.post('/jobs/{job_id}/tailor')
def make_tailored(job_id: int):
    try:
        pipeline.tailor_job(config.load(), job_id)
        return back(f'/jobs/{job_id}?view=resume', 'Tailored resume written. Check every line before you use it.')
    except ai.AIError as e:
        return back(f'/jobs/{job_id}?view=resume', str(e), 'err')


@app.post('/jobs/{job_id}/resume')
def save_tailored(job_id: int, text: str = Form(''), fmt: str = Form('')):
    """Save the edited tailored resume; with fmt=docx|pdf also download it."""
    j = db.one('SELECT * FROM jobs WHERE id=?', (job_id,))
    if not j:
        return back('/matches', 'That job no longer exists.', 'err')
    db.run("UPDATE jobs SET tailored_text=?, tailored=COALESCE(tailored, datetime('now')) WHERE id=?", (text.strip(), job_id))
    if fmt not in ('docx', 'pdf'):
        return back(f'/jobs/{job_id}?view=resume', 'Resume saved.')
    data = export.to_pdf(text) if fmt == 'pdf' else export.to_docx(text)
    return _download(data, fmt, export.filename(config.load()['profile']['name'], j, fmt))


@app.get('/healthz', response_class=PlainTextResponse)
def health():
    return 'ok'


@app.get('/version')
def version():
    return JSONResponse({'version': __version__, 'update': _update_state()})


def _update_state():
    return {'status': updates.STATE['status'], 'error': updates.STATE['error']}


@app.post('/update/check')
def update_check(back_to: str = Form('/settings?tab=schedule')):
    st = updates.check(force=True)
    target = back_to if back_to.startswith('/') and not back_to.startswith('//') else '/settings?tab=schedule'
    if st.get('error'):
        return back(target, f"Could not reach GitHub: {st['error']}", 'err')
    new = updates.available()
    return back(target, f"Job Seeker {new['latest']} is available." if new else f'You have the latest version ({__version__}).')


@app.post('/update/install')
def update_install(request: Request):
    err = updates.install()
    if err:
        return back('/settings?tab=schedule', err, 'err')
    return RedirectResponse('/update', status_code=303)


@app.get('/update', response_class=HTMLResponse)
def update_page(request: Request):
    return page(request, 'update.html')
