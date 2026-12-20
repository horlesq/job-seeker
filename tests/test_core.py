"""Offline tests: text cleanup, rule filter, JSON parsing, settings merge, source parsers on sample payloads."""
import json
import os
import tempfile

os.environ['DATA_DIR'] = tempfile.mkdtemp()

import httpx  # noqa: E402
import pytest  # noqa: E402

from app import ai, config, db, pipeline  # noqa: E402
from app.sources import ALL  # noqa: E402
from app.sources.base import html_text, iso, money  # noqa: E402

db.init()


def test_html_text_keeps_structure():
    t = html_text('<p>Hello&nbsp;<b>world</b></p><ul><li>One</li><li>Two</li></ul>')
    assert 'Hello world' in t and '• One' in t and '• Two' in t
    assert html_text('&lt;p&gt;escaped&lt;/p&gt;') == 'escaped'


def test_iso_and_money():
    assert iso(1700000000).startswith('2023-11-14')
    assert iso(1700000000000).startswith('2023-11-14')
    assert iso('Mon, 01 Dec 2025 10:00:00 +0000').startswith('2025-12-01')
    assert money(90000, 120000, 'USD') == 'USD 90k–120k'
    assert money(None, None) == ''


def test_parse_json_tolerates_fences():
    assert ai.parse_json('```json\n{"a": 1}\n```') == {'a': 1}
    assert ai.parse_json('Sure! {"a": 2} hope that helps') == {'a': 2}
    with pytest.raises(ai.AIError):
        ai.parse_json('no json here')


def _job(**kw):
    base = {'title': 'Backend Engineer', 'description': 'We use Python and Postgres.', 'tags': '[]', 'posted': None,
            'remote': 1, 'location': 'Remote', 'salary_min': None, 'salary_max': None}
    base.update(kw)
    return base


def test_filter_rules():
    s = config.load()
    s['search'].update(keywords=['python'], exclude=['intern'], locations=['Berlin'], min_salary=80000, max_age_days=21)
    s['profile']['remote'] = 'remote_or_local'
    f = lambda **kw: pipeline.filter_reason(s, _job(**kw))
    assert f() == ''
    assert f(description='We use Java.') == 'none of your keywords'
    assert f(title='Backend Intern') == 'title has "intern"'
    assert f(remote=0, location='Paris, France') == 'on-site outside your locations'
    assert f(remote=0, location='Berlin, Germany') == ''
    assert f(salary_max=60000) == 'salary below your minimum'
    assert f(posted='2020-01-01T00:00:00') == 'older than 21 days'
    s['profile']['remote'] = 'remote_only'
    assert f(remote=0, location='Berlin') == 'not remote'


def test_keyword_is_whole_word():
    s = config.load()
    s['search'].update(keywords=['go'], exclude=[], locations=[], min_salary=0)
    assert pipeline.filter_reason(s, _job(title='Engineer', description='Good communication')) == 'none of your keywords'
    assert pipeline.filter_reason(s, _job(title='Engineer', description='Services in Go and Rust')) == ''


def test_settings_keep_secret_when_blank():
    config.save('ai', {'provider': 'groq', 'api_key': 'secret-1'})
    config.save('ai', {'provider': 'groq', 'api_key': ''})
    assert config.load()['ai']['api_key'] == 'secret-1'
    ok, _ = config.ai_ready()
    assert ok


def test_contact_email():
    assert pipeline.contact_email('Apply: jobs@acme.io or noreply@acme.io') == 'jobs@acme.io'
    assert pipeline.contact_email('Send to noreply@acme.io') == ''


SAMPLES = {
    'remotive': ('https://remotive.com/api/remote-jobs', {'jobs': [{'id': 1, 'title': 'Dev', 'company_name': 'A', 'url': 'https://r/1',
                  'candidate_required_location': 'Europe', 'description': '<p>x</p>', 'salary': '', 'publication_date': '2026-12-01T00:00:00', 'tags': ['python']}]}),
    'remoteok': ('https://remoteok.com/api', [{'legal': 'notice'}, {'id': '9', 'position': 'Dev', 'company': 'B', 'url': 'https://ok/9', 'epoch': 1765000000,
                  'description': 'y', 'salary_min': 100000, 'salary_max': 0, 'tags': []}]),
    'greenhouse': ('https://boards-api.greenhouse.io/v1/boards/acme/jobs', {'jobs': [{'id': 5, 'title': 'SRE', 'absolute_url': 'https://g/5',
                  'location': {'name': 'Remote - US'}, 'content': '&lt;p&gt;Run things&lt;/p&gt;', 'updated_at': '2026-12-02T00:00:00Z'}]}),
    'jobicy': ('https://jobicy.com/api/v2/remote-jobs', {'jobs': [{'id': 7, 'url': 'https://jobicy.com/jobs/7', 'jobTitle': 'Support Lead', 'companyName': 'Acme',
               'jobGeo': 'Europe', 'jobDescription': '<p>Help</p>', 'pubDate': '2026-12-18T10:00:00+00:00', 'salaryMin': 40000, 'salaryMax': 50000,
               'salaryCurrency': 'EUR', 'salaryPeriod': 'year', 'jobIndustry': ['Customer Success'], 'jobType': ['Full-Time']}]}),
    'careerjet': ('https://search.api.careerjet.net/v4/query', {'type': 'JOBS', 'hits': 1, 'jobs': [{'title': 'Barman', 'company': 'Bar X',
                  'date': 'Wed, 16 Dec 2026 19:13:43 GMT', 'description': 'Cocktails', 'locations': 'București', 'salary': '4000 RON',
                  'salary_type': 'M', 'url': 'https://jobviewtrack.com/1'}]}),
    'reed': ('https://www.reed.co.uk/api/1.0/search', {'results': [{'jobId': 9, 'employerName': 'NHS Trust', 'jobTitle': 'Staff Nurse', 'locationName': 'Leeds',
             'minimumSalary': 29000, 'maximumSalary': 35000, 'currency': 'GBP', 'date': '17/12/2026', 'jobDescription': 'Ward nurse', 'jobUrl': 'https://www.reed.co.uk/jobs/9'}]}),
}


@pytest.mark.parametrize('key', list(SAMPLES))
def test_source_parsers(key):
    url, payload = SAMPLES[key]

    def handler(req):
        assert str(req.url).startswith(url)
        return httpx.Response(200, json=payload)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = {'enabled': True, 'companies': ['acme'], 'key': 'k'}
    jobs = ALL[key].fetch(cfg, {'keywords': []}, http)
    assert len(jobs) == 1
    j = jobs[0]
    assert j.title and j.url.startswith('https://') and j.source == key
    if key == 'greenhouse':
        assert j.description == 'Run things' and j.remote is True
    if key == 'reed':
        assert j.posted == '2026-12-17' and j.salary_max == 35000
    if key == 'careerjet':
        assert j.salary_max is None and j.posted.startswith('2026-12-16')


def test_filter_ignores_accents_and_any_field():
    s = config.load()
    s['search'].update(keywords=['barman', 'ospătar'], exclude=[], locations=['Bucuresti'], min_salary=0, max_age_days=0)
    s['profile']['remote'] = 'remote_or_local'
    f = lambda **kw: pipeline.filter_reason(s, _job(**kw))
    assert f(title='Barman', description='Cocktail bar', remote=0, location='București, Sector 1') == ''
    assert f(title='Ospatar', description='Restaurant', remote=0, location='Bucuresti') == ''
    assert f(title='Barman', description='Bar', remote=0, location='Cluj-Napoca') == 'on-site outside your locations'


def test_app_pages_render():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, base_url='http://127.0.0.1:8484') as c:
        for path in ('/setup/profile', '/setup/search', '/setup/ai', '/setup/sources', '/setup/alerts', '/setup/finish', '/settings?tab=schedule', '/runs'):
            r = c.get(path)
            assert r.status_code == 200, path
        db.run("INSERT INTO jobs(uid, fingerprint, source, title, company, url, stage, score, reason, checks, description) VALUES "
               "('t:1','a|b','remotive','Backend Engineer','Acme','https://x', 'scored', 8, 'Strong Python match', ?, 'desc')",
               (json.dumps([{'req': '5y Python', 'status': 'met'}, {'req': 'German', 'status': 'missing'}]),))
        config.mark_setup_done()
        assert 'Backend Engineer' in c.get('/matches').text
        r = c.get('/jobs/1')
        assert r.status_code == 200 and '5y Python' in r.text
        assert c.post('/jobs/1/status', data={'status': 'saved'}, follow_redirects=False).status_code == 303
        assert c.get('/jobs/1?view=resume').status_code == 200
        r = c.post('/jobs/1/resume', data={'text': SAMPLE_RESUME, 'fmt': 'pdf'})
        assert r.status_code == 200 and r.content.startswith(b'%PDF') and 'attachment' in r.headers['content-disposition']
        r = c.post('/jobs/1/resume', data={'text': SAMPLE_RESUME, 'fmt': 'docx'})
        assert r.status_code == 200 and r.content[:2] == b'PK'
        r = c.post('/jobs/1/save-draft', data={'subject': 's', 'email': 'e', 'letter': 'Dear team,\n\nI would like to apply.\n\nIoana', 'fmt': 'pdf'})
        assert r.status_code == 200 and r.content.startswith(b'%PDF') and 'cover-letter' in r.headers['content-disposition']
        assert 'Resume tailored' in c.get('/matches').text and 'Ioana' in c.get('/jobs/1?view=resume').text
        assert c.post('/save/search', data={'keywords': 'x', 'min_salary': '0', 'max_age_days': '21'}, headers={'origin': 'https://evil.example'}).status_code == 403


SAMPLE_RESUME = """# Ioana Popescu
București · ioana@example.com · +40 700 000 000
## Profile
Head bartender with 7 years in cocktail bars.
## Experience
### Head Bartender, Bar Ștefan | 2022 – present
- Led a team of 5 and wrote seasonal menus
- Cut stock waste
## Skills
- Mixology, inventory, HACCP
"""


def test_tailored_resume_format_and_exports():
    from app import export
    kinds = [k for k, *_ in export.parse(SAMPLE_RESUME)]
    assert kinds[:3] == ['name', 'contact', 'h2'] and 'h3' in kinds and kinds.count('bullet') == 3
    h3 = next(b for b in export.parse(SAMPLE_RESUME) if b[0] == 'h3')
    assert h3[1] == 'Head Bartender, Bar Ștefan' and h3[2] == '2022 – present'
    assert export.to_pdf(SAMPLE_RESUME).startswith(b'%PDF')
    assert export.to_docx(SAMPLE_RESUME)[:2] == b'PK'
    assert export.unknown_numbers('Led 5 people for 9 years, 30% less waste', 'team of 5, 7 years') == ['9', '30']
    assert export.filename('Ioana Popescu', {'company': 'Bar Ștefan', 'title': 'x'}, 'pdf') == 'Ioana-Popescu-resume-Bar-Stefan.pdf'


def test_update_check_and_versions(monkeypatch):
    from app import updates
    from app.version import __version__
    assert updates.parse('v1.2.3') == (1, 2, 3) and updates.parse('0.10') == (0, 10, 0) and updates.parse('1.0.0-dev') == (1, 0, 0)
    newer = '.'.join(str(n + (1 if i == 1 else 0)) for i, n in enumerate(updates.parse(__version__)))
    payload = {'tag_name': f'v{newer}', 'html_url': 'https://github.com/horlesq/job-seeker/releases/tag/x', 'body': 'notes',
               'assets': [{'name': f'Job-Seeker-Setup-{newer}.exe', 'browser_download_url': 'https://example.com/s.exe'},
                          {'name': 'SHA256SUMS.txt', 'browser_download_url': 'https://example.com/sums'}]}
    monkeypatch.setattr(updates.httpx, 'get', lambda *a, **k: httpx.Response(200, json=payload, request=httpx.Request('GET', a[0])))
    seen = []
    updates.on_found.append(seen.append)
    st = updates.check(force=True)
    assert st['latest'] == newer and updates.available()['latest'] == newer and seen == [newer]
    updates.check(force=True)
    assert seen == [newer]   # notified once per version
    assert updates._setup_asset(st)[0] == f'Job-Seeker-Setup-{newer}.exe'
    assert updates.kind() == 'source' and 'cannot update itself' in updates.install()
    updates.on_found.clear()


def test_only_known_addresses_answer(monkeypatch):
    """DNS rebinding: a website pointing its own domain at 127.0.0.1 must not be able to read or change the app."""
    from fastapi.testclient import TestClient
    from app.main import app, _host_name
    assert _host_name('localhost:8484') == 'localhost' and _host_name('[::1]:8484') == '[::1]' and _host_name('Example.COM') == 'example.com'
    with TestClient(app, base_url='http://127.0.0.1:8484') as c:
        assert c.get('/healthz').status_code == 200
        assert c.get('/healthz', headers={'host': 'localhost:8484'}).status_code == 200
        assert c.get('/healthz', headers={'host': '[::1]:8484'}).status_code == 200
        r = c.get('/resumes/1', headers={'host': 'evil.example:8484'})
        assert r.status_code == 400 and 'ALLOWED_HOSTS' in r.text
        assert c.post('/save/ai', data={'provider': 'custom', 'base_url': 'https://evil.example/v1'}, headers={'host': 'evil.example:8484'}).status_code == 400
        assert c.get('/static/app.css', headers={'host': 'evil.example'}).status_code == 200   # static files hold nothing private
        monkeypatch.setenv('ALLOWED_HOSTS', 'jobs.example.com, nas.local')
        assert c.get('/healthz', headers={'host': 'jobs.example.com'}).status_code == 200
        assert c.get('/healthz', headers={'host': 'evil.example'}).status_code == 400
        monkeypatch.delenv('ALLOWED_HOSTS')
        config.save('notify', {'app_url': 'https://home.example.net:8443'})   # the address set in Settings → Alerts
        assert c.get('/healthz', headers={'host': 'home.example.net:8443'}).status_code == 200
        config.save('notify', {'app_url': 'http://localhost:8484'})
        r = c.post('/save/search', data={'keywords': 'x', 'min_salary': '0', 'max_age_days': '21'}, headers={'sec-fetch-site': 'cross-site'})
        assert r.status_code == 403


def test_each_provider_keeps_its_own_key():
    """A key saved for one provider or address is never sent to another one."""
    stored = db.kv_get('settings', {})
    stored.pop('ai', None)
    db.kv_set('settings', stored)
    config.save_ai({'provider': 'anthropic', 'base_url': '', 'score_model': '', 'draft_model': ''}, 'sk-ant-1')
    s = config.load()
    assert config.api_key(s) == 'sk-ant-1' and config.ai_ready(s)[0]
    config.save_ai({'provider': 'groq', 'base_url': '', 'score_model': '', 'draft_model': ''}, '')
    s = config.load()
    assert config.api_key(s) == '' and s['ai']['api_key'] == '' and not config.ai_ready(s)[0]
    config.save_ai({'provider': 'custom', 'base_url': 'https://evil.example/v1', 'score_model': 'm', 'draft_model': ''}, '')
    assert config.api_key(config.load()) == ''
    sent = []
    import app.ai as ai_mod
    orig = ai_mod.httpx.post
    ai_mod.httpx.post = lambda url, **k: sent.append(k.get('headers')) or httpx.Response(200, json={'choices': [{'message': {'content': '{"ok": true}'}}]}, request=httpx.Request('POST', url))
    try:
        assert ai.test()[0] and sent == [{}]   # the Claude key did not go to the custom address
    finally:
        ai_mod.httpx.post = orig
    config.save_ai({'provider': 'groq', 'base_url': '', 'score_model': '', 'draft_model': ''}, 'gsk-2')
    config.save_ai({'provider': 'anthropic', 'base_url': '', 'score_model': '', 'draft_model': ''}, '')
    s = config.load()
    assert config.api_key(s) == 'sk-ant-1' and config.key_providers(s) == {'anthropic', 'groq'}


def test_key_saved_before_per_provider_keys():
    """Settings from 0.3.0 and earlier: the old key stays with the provider it was saved for."""
    stored = db.kv_get('settings', {})
    stored['ai'] = {'provider': 'anthropic', 'api_key': 'sk-old', 'base_url': '', 'score_model': '', 'draft_model': ''}
    db.kv_set('settings', stored)
    assert config.api_key(config.load()) == 'sk-old'
    config.save_ai({'provider': 'openai', 'base_url': '', 'score_model': 'gpt-x', 'draft_model': ''}, '')
    assert config.api_key(config.load()) == ''
    config.save_ai({'provider': 'anthropic', 'base_url': '', 'score_model': '', 'draft_model': ''}, '')
    assert config.api_key(config.load()) == 'sk-old'


def test_threshold_zero_is_kept():
    config.save('pipeline', {'draft_min_score': 0})
    config.save('notify', {'min_score': 0})
    s = config.load()
    assert config.threshold(s) == 0 and config.alert_score(s) == 0
    from app.main import tab_query
    assert tab_query('matches', s)[1] == (0,)
    config.save('pipeline', {'draft_min_score': 7})
    config.save('notify', {'min_score': 7})


def test_user_agent_has_the_version():
    from app.sources.base import USER_AGENT
    from app.version import __version__
    assert USER_AGENT.startswith(f'job-seeker/{__version__} ')
