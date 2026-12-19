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
}


@pytest.mark.parametrize('key', list(SAMPLES))
def test_source_parsers(key):
    url, payload = SAMPLES[key]

    def handler(req):
        assert str(req.url).startswith(url)
        return httpx.Response(200, json=payload)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    cfg = {'enabled': True, 'companies': ['acme']}
    jobs = ALL[key].fetch(cfg, {'keywords': []}, http)
    assert len(jobs) == 1
    j = jobs[0]
    assert j.title and j.url.startswith('https://') and j.source == key
    if key == 'greenhouse':
        assert j.description == 'Run things' and j.remote is True


def test_app_pages_render():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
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
        assert c.post('/save/search', data={'keywords': 'x', 'min_salary': '0', 'max_age_days': '21'}, headers={'origin': 'https://evil.example'}).status_code == 403
