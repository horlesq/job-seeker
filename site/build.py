"""Builds the Job Seeker website (job-seeker.horly.dev) into site/dist: the landing page and the docs.

    python site/build.py

No dependencies beyond Python 3.10. Pages are plain HTML with a few {{placeholders}}:
{{icon:name}}, {{fit:N}}, {{fitlg:N}}, {{url:win|mac|linux|sums}}, {{size:win|mac|linux}}, {{v}}, and the digest
placeholders on the landing page. Docs pages start with a JSON comment: <!-- {"title": ..., "lead": ..., "order": n} -->.
The sample jobs on the landing page are made up and labelled as such on the page.
"""
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
DIST = HERE / 'dist'
SITE = 'https://job-seeker.horly.dev'
REPO = 'https://github.com/horlesq/job-seeker'

# The release the static links point at; the page asks GitHub for the latest one when it loads.
VERSION = re.search(r"__version__ = '([^']+)'", (ROOT / 'app' / 'version.py').read_text()).group(1)
ASSETS = {
    'win': (f'Job-Seeker-Setup-{VERSION}.exe', '30 MB'),
    'mac': (f'Job-Seeker-{VERSION}-macOS.dmg', '38 MB'),
    'macintel': (f'Job-Seeker-{VERSION}-macOS-Intel.dmg', '41 MB'),
    'linux': (f'Job-Seeker-{VERSION}-linux-x64.tar.gz', '59 MB'),
    'sums': ('SHA256SUMS.txt', ''),
}

ICONS = {   # Lucide (ISC licence), 24px grid
    'download': '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
    'check': '<path d="M20 6 9 17l-5-5"/>',
    'minus': '<path d="M5 12h14"/>',
    'x': '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    'plus': '<path d="M5 12h14"/><path d="M12 5v14"/>',
    'right': '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    'left': '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    'alert': '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    'file': '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>',
    'lock': '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    'send': '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    'monitor': '<rect width="20" height="14" x="2" y="3" rx="2"/><line x1="8" x2="16" y1="21" y2="21"/><line x1="12" x2="12" y1="17" y2="21"/>',
    'laptop': '<path d="M18 5a2 2 0 0 1 2 2v8.526a2 2 0 0 0 .212.897l1.068 2.127a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45l1.068-2.127A2 2 0 0 0 4 15.526V7a2 2 0 0 1 2-2z"/><path d="M20.054 15.987H3.946"/>',
    'terminal': '<polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/>',
    'package': '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><polyline points="3.29 7 12 12 20.71 7"/><path d="m7.5 4.27 9 5.15"/>',
    'chevron': '<path d="m6 9 6 6 6-6"/>',
    'menu': '<line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="6" y2="6"/><line x1="4" x2="20" y1="18" y2="18"/>',
}
GITHUB = ('<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')

# ---------- the sample mornings on the landing page (made-up jobs; the page says so) ----------
# reasons: what the app's scoring step writes. Counts: new jobs -> dropped by the rules -> scored (60 a run at most) -> matches (7+).
FIELDS = {
    'bartender': {
        'label': 'Bartender', 'where': 'Bucharest',
        'sources': [('Jooble', 498), ('Careerjet', 377), ('Arbeitnow', 93), ('Remote OK', 79), ('Himalayas', 71), ('Jobicy', 64), ('Remotive', 52), ('We Work Remotely', 38)],
        'drops': [('none of your keywords', 1011), ('on-site outside your locations', 132), ('older than 21 days', 48), ('title has "intern"', 23)],
        'jobs': [
            (9, 'Head Bartender', 'Linden Cocktail Bar', 'Bucharest, Old Town', 'Met: 7 years behind cocktail bars, leading a team, menu creation. No gaps.', ''),
            (8, 'Senior Bartender, lobby bar', 'Grand Arcade Hotel', 'Bucharest, Sector 1', 'Met: hotel bar experience, English and Italian for guests. No gaps.', ''),
            (7, 'Bar Manager', 'Hotel Aurora', 'Bucharest, Sector 1', 'Hotel bar and team lead fit. <b>Partial:</b> stock and cost control appear only briefly on your resume.', ''),
            (7, 'Bartender, summer season', 'Riviera Beach Club', 'Mamaia, Constanța', 'Seasonal bar work fits your plans. <b>Partial:</b> June to September only, on the coast.', ''),
        ],
    },
    'nurse': {
        'label': 'Nurse', 'where': 'Leeds',
        'sources': [('Reed', 431), ('Adzuna', 302), ('Jooble', 189), ('Jobicy', 64)],
        'drops': [('none of your keywords', 801), ('on-site outside your locations', 87), ('older than 21 days', 29), ('title has "student"', 11)],
        'jobs': [
            (9, 'Staff Nurse, Acute Medicine', 'Aire Valley Hospital', 'Leeds', 'Met: NMC registration, 4 years on acute wards, IV therapy. No gaps.', ''),
            (8, 'Community Nurse', 'Kirkstall Health Partnership', 'Leeds', 'Met: NMC registration, full driving licence, wound care. No gaps.', ''),
            (7, 'Practice Nurse', 'Roundhay Medical Group', 'Leeds', 'Ward skills transfer well. <b>Partial:</b> asks for GP practice experience.', ''),
            (7, 'Senior Nurse, elderly care', 'Moorland Care Homes', 'Wakefield', 'Care home experience fits. <b>Partial:</b> leading a shift of 6 carers.', ''),
        ],
    },
    'accountant': {
        'label': 'Accountant', 'where': 'Toronto',
        'sources': [('Adzuna', 611), ('Jooble', 498), ('Careerjet', 302), ('Himalayas', 81), ('Jobicy', 48)],
        'drops': [('none of your keywords', 1238), ('on-site outside your locations', 171), ('older than 21 days', 52), ('title has "junior"', 28)],
        'jobs': [
            (9, 'Senior Accountant', 'Harbourline Logistics', 'Toronto, hybrid', 'Met: CPA, 6 years of month-end close, NetSuite. No gaps.', ''),
            (8, 'Financial Accountant', 'Maple &amp; Rowe Foods', 'Mississauga', 'Met: CPA, IFRS reporting, intercompany accounts. No gaps.', ''),
            (7, 'Assistant Controller', 'Bayview Dental Group', 'Toronto', 'Reporting and close fit. <b>Partial:</b> asks for managing a team; you led one analyst.', ''),
        ],
    },
    'electrician': {
        'label': 'Electrician', 'where': 'Munich',
        'sources': [('Jooble', 302), ('Careerjet', 221), ('Arbeitnow', 211)],
        'drops': [('none of your keywords', 571), ('on-site outside your locations', 84), ('older than 21 days', 26), ('title has "Praktikum"', 9)],
        'jobs': [
            (9, 'Elektriker (m/w/d) Gebäudetechnik', 'Isartal Haustechnik', 'München', 'Met: journeyman certificate, 5 years of building installations, German B2. No gaps.', 'German'),
            (8, 'Electrician, solar installations', 'Sonnenfeld Energie', 'Munich region', 'Met: PV installation, driving licence B, work at height. No gaps.', ''),
            (7, 'Servicetechniker Elektro', 'Alpen Facility Services', 'München', 'Maintenance work fits. <b>Partial:</b> KNX programming is mentioned only once.', 'German'),
            (7, 'Elektroniker für Betriebstechnik', 'Brauerei am Anger', 'Freising', 'Industrial work fits. <b>Partial:</b> PLC controls at a basic level only.', 'German'),
        ],
    },
    'developer': {
        'label': 'Developer', 'where': 'remote',
        'sources': [('Hacker News', 212), ('Remotive', 402), ('Himalayas', 388), ('Remote OK', 341), ('We Work Remotely', 296), ('Greenhouse boards', 190), ('Jobicy', 189)],
        'drops': [('none of your keywords', 1402), ('not remote', 431), ('older than 21 days', 98), ('title has "junior"', 27)],
        'jobs': [
            (9, 'Backend Engineer, Python', 'Fernway', 'Remote, EU', 'Met: 6 years of Python, PostgreSQL, AWS. No gaps.', ''),
            (8, 'Platform Engineer', 'Quillstack', 'Remote, Europe', 'Met: Kubernetes, Terraform, on-call experience. No gaps.', ''),
            (7, 'Senior Software Engineer', 'Northmoor Health', 'Remote, UK or EU', 'Backend work fits. <b>Partial:</b> healthcare data (HL7) experience.', ''),
        ],
    },
}
ORDER = ['bartender', 'nurse', 'accountant', 'electrician', 'developer']
MAX_SCORE = 60


def field_numbers(f):
    new = sum(n for _, n in f['sources'])
    dropped = sum(n for _, n in f['drops'])
    left = new - dropped
    scored = min(left, MAX_SCORE)
    assert scored == left, 'keep the sample under the per-run cap'
    return new, dropped, scored, len(f['jobs'])


def log_lines(f):
    """The run log, in the app's own wording (app/pipeline.py)."""
    new, dropped, scored, matches = field_numbers(f)
    t = 8 * 3600 + 1
    out = []

    def at(sec):
        return f'{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}'
    for k, (label, n) in enumerate(f['sources']):
        out.append((at(t), f'{label}: {n + (n * 7 + k * 13) // 50} jobs, {n} new', ''))
        t += 2 + (k * 5) % 3
    out.append((at(t), f'filter: {dropped} dropped by your rules, {scored} waiting for scoring', ''))
    out.append((at(t), f'scoring {scored} jobs', ''))
    t += scored * 3 + 17
    out.append((at(t), f'scored {scored}, {matches} matches', 'hi'))
    t += matches * 14 + 5
    out.append((at(t), f'wrote {matches} drafts', ''))
    out.append((at(t + 1), f'alerts: emailed {matches} matches', ''))
    return out, at(t + 1)[:5]


def field_json(key):
    f = FIELDS[key]
    new, dropped, scored, matches = field_numbers(f)
    lines, done = log_lines(f)
    return {'label': f['label'], 'where': f['where'], 'new': new, 'dropped': dropped, 'scored': scored, 'matches': matches, 'done': done,
            'jobs': [{'score': s, 'title': t, 'company': c, 'place': p, 'reason': r, 'lang': lang} for s, t, c, p, r, lang in f['jobs']],
            'drops': [{'label': l, 'n': n} for l, n in f['drops']], 'log': [{'t': a, 'm': b, 'c': c} for a, b, c in lines]}


# ---------- small renderers (the same markup is built by site.js when the field changes) ----------

def icon(name, cls='icon'):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def fit(score, lg=False, th=7):
    k = 'match' if score >= th else ('mid' if score >= 4 else 'lo')
    ticks = ''.join(f'<i style="--k:{t}"{" class=on" if t < score else ""}></i>' for t in range(10))
    label = f'Fit {score} out of 10' + (', a match' if k == 'match' else '')
    return (f'<div class="fit fit--{k}{" fit--lg" if lg else ""}" role="img" aria-label="{label}"><span class="fit__n">{score}<small>/10</small></span>'
            f'<span class="fit__ticks" aria-hidden="true">{ticks}</span></div>')


def n(x):
    return f'{x:,}'


def digest_rows(f):
    out = []
    for i, (s, t, c, p, r, lang) in enumerate(f['jobs']):
        chip = f'<span class="chip chip--draft">{icon("check")}Draft ready{" · " + lang if lang else ""}</span>'
        out.append(f'<li class="m" style="--i:{i}">{fit(s)}<div><div class="m__title">{t}</div><div class="m__meta"><span>{c}</span><span>{p}</span></div>'
                   f'<p class="m__reason">{r}</p></div><div class="m__side">{chip}</div></li>')
    return '\n'.join(out)


def funnel(f):
    new, dropped, scored, matches = field_numbers(f)
    return (f'<li><span><b>{n(new)}</b> new</span></li><li><span><b>{n(dropped)}</b> dropped by your rules</span></li>'
            f'<li><span><b>{n(scored)}</b> scored</span></li><li class="is-match"><span><b>{matches}</b> matches</span></li>')


def log_html(f):
    lines, _ = log_lines(f)
    return '\n'.join(f'<span class="t">{t}</span> <span{" class=hi" if c else ""}>{html.escape(m)}</span>' for t, m, c in lines)


def drops_html(f):
    new, dropped, scored, matches = field_numbers(f)
    rows = ['<li class="drops__group">Dropped by your rules, before any AI call</li>']
    for label, k in f['drops']:
        rows.append(f'<li><span class="drops__label">{html.escape(label)}</span><span class="drops__n">{n(k)}</span><span class="drops__bar"><i style="--w:{k / new * 100:.2f}%"></i></span></li>')
    rows.append('<li class="drops__group">Sent to your AI</li>')
    rows.append(f'<li class="is-ai"><span class="drops__label">scored against your resume</span><span class="drops__n">{n(scored)}</span><span class="drops__bar"><i style="--w:{scored / new * 100:.2f}%"></i></span></li>')
    rows.append(f'<li class="is-match"><span class="drops__label">matches, 7 or more: drafts written</span><span class="drops__n">{matches}</span><span class="drops__bar"><i style="--w:{matches / new * 100:.2f}%"></i></span></li>')
    return '\n'.join(rows)


def field_tabs():
    return ''.join(f'<button type="button" data-field="{k}" aria-pressed="{"true" if k == ORDER[0] else "false"}">{FIELDS[k]["label"]}</button>' for k in ORDER)


# ---------- page shell ----------

NAV = [('/#overnight', 'How it works'), ('/#private', 'Privacy'), ('/#sources', 'Sources'), ('/docs/', 'Docs')]


def shell(*, title, desc, path, body, docs=False, active=''):
    nav = ''.join(f'<a href="{h}"{" aria-current=page" if active == h else ""}>{t}</a>' for h, t in NAV)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Job Seeker">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f7f7f8" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b0b0d" media="(prefers-color-scheme: dark)">
<link rel="icon" href="/brand/logo-small.svg" type="image/svg+xml">
<link rel="icon" href="/brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/brand/apple-touch-icon.png">
<link rel="preload" href="/fonts/geist-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/site.css?v={{{{css}}}}">
<script src="/site.js?v={{{{js}}}}" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top{' top--docs' if docs else ''}">
  <div class="wrap top__in">
    <a class="brand" href="/"><img src="/brand/logo.svg" alt="" width="28" height="28"><span>Job Seeker</span></a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    <div class="top__right">
      <a class="top__gh" href="{REPO}">{GITHUB}<span>GitHub</span></a>
      <a class="btn btn--primary btn--sm" href="/#download" data-dl="auto">{icon('download')}<span>Download</span></a>
    </div>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="wrap foot__in">
    <div class="foot__brand">
      <a class="brand" href="/"><img src="/brand/logo.svg" alt="" width="28" height="28"><span>Job Seeker</span></a>
      <p>A private daily job search for any field. Free and open source under the MIT licence. It drafts applications; you send them.</p>
    </div>
    <div class="foot__cols">
      <div><h2 class="foot__h">Get it</h2><ul><li><a href="/#download">Download</a></li><li><a href="{REPO}/releases">All releases</a></li><li><a href="/docs/install/">Install guide</a></li><li><a href="/docs/changelog/">Changelog</a></li></ul></div>
      <div><h2 class="foot__h">Docs</h2><ul><li><a href="/docs/setup/">First setup</a></li><li><a href="/docs/sources/">Job sources</a></li><li><a href="/docs/ai/">AI providers</a></li><li><a href="/docs/troubleshooting/">Troubleshooting</a></li></ul></div>
      <div><h2 class="foot__h">Project</h2><ul><li><a href="{REPO}">Source code</a></li><li><a href="{REPO}/issues">Report a problem</a></li><li><a href="/docs/development/">Contribute</a></li><li><a href="{REPO}/blob/main/LICENSE">MIT licence</a></li></ul></div>
    </div>
  </div>
</footer>
</body>
</html>
'''


def fill(text):
    """Placeholders shared by every page."""
    text = re.sub(r'\{\{icon:([a-z]+)\}\}', lambda m: icon(m.group(1)), text)
    text = re.sub(r'\{\{fitlg:(\d+)\}\}', lambda m: fit(int(m.group(1)), lg=True), text)
    text = re.sub(r'\{\{fit:(\d+)\}\}', lambda m: fit(int(m.group(1))), text)
    text = re.sub(r'\{\{url:([a-z]+)\}\}', lambda m: f'{REPO}/releases/download/v{VERSION}/{ASSETS[m.group(1)][0]}', text)
    text = re.sub(r'\{\{file:([a-z]+)\}\}', lambda m: ASSETS[m.group(1)][0], text)
    text = re.sub(r'\{\{size:([a-z]+)\}\}', lambda m: ASSETS[m.group(1)][1], text)
    return text.replace('{{v}}', VERSION).replace('{{repo}}', REPO).replace('{{github}}', GITHUB)


# ---------- docs ----------

GROUPS = [('Start', ['index', 'install', 'setup']),
          ('Using it', ['sources', 'ai', 'scores', 'applications', 'alerts', 'schedule']),
          ('Reference', ['privacy', 'docker', 'troubleshooting', 'development', 'changelog'])]


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', re.sub(r'<[^>]+>', '', s).lower()).strip('-')


def load_docs():
    pages = {}
    for p in sorted((HERE / 'docs').glob('*.html')):
        raw = p.read_text()
        m = re.match(r'\s*<!--\s*(\{.*?\})\s*-->\s*', raw, re.S)
        meta = json.loads(m.group(1))
        body = raw[m.end():]
        # ids on h2 for the contents list and deep links
        body = re.sub(r'<h2>(.*?)</h2>', lambda mm: f'<h2 id="{slugify(mm.group(1))}">{mm.group(1)}</h2>', body)
        toc = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
        pages[p.stem] = {**meta, 'body': body, 'toc': toc}
    return pages


def doc_href(slug):
    return '/docs/' if slug == 'index' else f'/docs/{slug}/'


def render_doc(slug, pages):
    pg = pages[slug]
    group = next(g for g, slugs in GROUPS if slug in slugs)
    flat = [s for _, slugs in GROUPS for s in slugs]
    i = flat.index(slug)
    links = ''.join(f'<p class="side__h">{g}</p><ul>' + ''.join(
        f'<li><a href="{doc_href(s)}"{" aria-current=page" if s == slug else ""}>{pages[s]["nav"]}</a></li>' for s in slugs) + '</ul>' for g, slugs in GROUPS)
    toc = ''
    if len(pg['toc']) > 1:
        toc = '<aside class="toc" aria-label="On this page"><p class="toc__h">On this page</p><ul>' + ''.join(
            f'<li><a href="#{a}">{re.sub(r"<[^>]+>", "", t)}</a></li>' for a, t in pg['toc']) + '</ul></aside>'
    prev = f'<a class="prev" href="{doc_href(flat[i - 1])}"><small>Previous</small><span>{pages[flat[i - 1]]["nav"]}</span></a>' if i > 0 else ''
    nxt = f'<a class="next" href="{doc_href(flat[i + 1])}"><small>Next</small><span>{pages[flat[i + 1]]["nav"]}</span></a>' if i + 1 < len(flat) else ''
    body = f'''<div class="wrap docs">
  <div class="side">
    <details class="side__menu"><summary>Docs: {pg["nav"]}{icon("chevron")}</summary><nav aria-label="Docs">{links}</nav></details>
    <nav class="side__full" aria-label="Docs">{links}</nav>
  </div>
  <article class="doc">
    <div class="doc__kicker">Docs · {group}</div>
    <h1>{pg["title"]}</h1>
    <p class="lead">{pg["lead"]}</p>
    {pg["body"]}
    <nav class="pager" aria-label="Previous and next">{prev}{nxt}</nav>
  </article>
  {toc}
</div>'''
    title = 'Job Seeker docs' if slug == 'index' else f'{re.sub(r"<[^>]+>", "", pg["title"])} · Job Seeker docs'
    return fill(shell(title=title, desc=re.sub(r'<[^>]+>', '', pg['lead']), path=doc_href(slug), body=body, docs=True, active='/docs/'))


# ---------- build ----------

def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    static = HERE / 'static'
    for p in static.iterdir():
        if p.is_file():
            shutil.copy(p, DIST / p.name)
    (DIST / 'fonts').mkdir()
    for p in (ROOT / 'app' / 'static' / 'fonts').glob('*.woff2'):
        shutil.copy(p, DIST / 'fonts' / p.name)
    shutil.copy(ROOT / 'app' / 'static' / 'fonts' / 'OFL.txt', DIST / 'fonts' / 'OFL.txt')
    shutil.copytree(ROOT / 'app' / 'static' / 'brand', DIST / 'brand')
    if (HERE / 'shots').exists():
        shutil.copytree(HERE / 'shots', DIST / 'shots')
    if (HERE / 'og.png').exists():
        shutil.copy(HERE / 'og.png', DIST / 'og.png')

    stamp = {k: hashlib.sha1((DIST / f'site.{k}').read_bytes()).hexdigest()[:8] for k in ('css', 'js')}

    def write(path, text):
        text = text.replace('{{css}}', stamp['css']).replace('{{js}}', stamp['js'])
        out = DIST / path.lstrip('/') / 'index.html' if path.endswith('/') else DIST / path.lstrip('/')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)

    # landing page
    f0 = FIELDS[ORDER[0]]
    new, dropped, scored, matches = field_numbers(f0)
    _, done = log_lines(f0)
    body = (HERE / 'src' / 'index.html').read_text()
    body = (body.replace('{{tabs}}', field_tabs()).replace('{{rows}}', digest_rows(f0)).replace('{{funnel}}', funnel(f0))
            .replace('{{log}}', log_html(f0)).replace('{{drops}}', drops_html(f0)).replace('{{done}}', done)
            .replace('{{matches}}', str(matches)).replace('{{new}}', n(new)).replace('{{where}}', f0['where'])
            .replace('{{fields_json}}', json.dumps({k: field_json(k) for k in ORDER}, ensure_ascii=False).replace('</', '<\\/')))
    write('/', fill(shell(title='Job Seeker: a private daily job search for any field',
                          desc='Job Seeker searches job boards every day, scores each job against your resume with the AI you choose, and drafts the '
                               'application for the best ones. Free, open source, runs on your own computer.',
                          path='/', body=body)))

    pages = load_docs()
    for slug in pages:
        write(doc_href(slug), render_doc(slug, pages))

    nf = fill(shell(title='Page not found · Job Seeker', desc='This page does not exist.', path='/404', body='''<section class="sec"><div class="wrap">
<div class="kicker">404</div><h2>Nothing here.</h2><div class="sec__intro"><p>The page may have moved. Try the <a href="/docs/">docs</a> or the <a href="/">home page</a>.</p></div></div></section>'''))
    write('/404.html', nf)
    urls = ['/'] + [doc_href(s) for _, slugs in GROUPS for s in slugs]
    (DIST / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + ''.join(f'  <url><loc>{SITE}{u}</loc></url>\n' for u in urls) + '</urlset>\n')
    (DIST / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    (DIST / '_headers').write_text('/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  X-Frame-Options: DENY\n'
                                   "  Content-Security-Policy: default-src 'self'; img-src 'self' data:; connect-src 'self' https://api.github.com; "
                                   "script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'\n"
                                   '/fonts/*\n  Cache-Control: public, max-age=31536000, immutable\n')
    missing = [s for _, slugs in GROUPS for s in slugs if s not in pages]
    assert not missing, f'docs pages missing: {missing}'
    print(f'built {len(urls) + 1} pages into {DIST}')


if __name__ == '__main__':
    build()
