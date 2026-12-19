"""Aggregators with free API keys. They search by keyword, so the app sends your keywords."""
from .base import Job, Source, html_text, iso, mentions_remote, money

MAX_TERMS = 5  # one call per keyword, at most this many


def _terms(search):
    return (search.get('keywords') or [''])[:MAX_TERMS]


class Adzuna(Source):
    key, label, site = 'adzuna', 'Adzuna', 'https://www.adzuna.com'
    about = 'Big aggregator in ~20 countries (US, UK, CA, AU, DE...). Free key at developer.adzuna.com. Descriptions are short snippets.'
    fields = (('app_id', 'App ID', 'text'), ('app_key', 'App key', 'secret'), ('country', 'Country code (us, gb, ca, au, de...)', 'text'),
              ('where', 'Where (city or region, optional)', 'text'))
    needs = ('app_id', 'app_key')

    def fetch(self, cfg, search, http):
        out = []
        country = (cfg.get('country') or 'us').lower().strip()
        for t in _terms(search):
            p = {'app_id': cfg['app_id'], 'app_key': cfg['app_key'], 'results_per_page': 50, 'what': t,
                 'max_days_old': search.get('max_age_days') or 21, 'content-type': 'application/json'}
            if cfg.get('where'):
                p['where'] = cfg['where']
            r = http.get(f'https://api.adzuna.com/v1/api/jobs/{country}/search/1', params=p)
            if r.status_code in (401, 403):
                raise ValueError('Adzuna rejected the app id / key')
            r.raise_for_status()
            for j in r.json().get('results', []):
                loc = (j.get('location') or {}).get('display_name', '')
                desc = html_text(j.get('description'))
                out.append(Job('adzuna', str(j['id']), html_text(j.get('title')), (j.get('company') or {}).get('display_name', ''),
                               j.get('redirect_url', ''), location=loc, description=desc, remote=True if mentions_remote(loc, j.get('title')) else None,
                               salary=money(j.get('salary_min'), j.get('salary_max')), salary_min=j.get('salary_min'), salary_max=j.get('salary_max'),
                               posted=iso(j.get('created')), tags=[j.get('contract_time') or '']))
        return out


class USAJobs(Source):
    key, label, site = 'usajobs', 'USAJOBS', 'https://www.usajobs.gov'
    about = 'US federal government jobs. Free key at developer.usajobs.gov (the email you registered goes in the request header).'
    fields = (('email', 'Registered email', 'text'), ('key', 'API key', 'secret'), ('location', 'Location (optional)', 'text'))
    needs = ('email', 'key')

    def fetch(self, cfg, search, http):
        out = []
        headers = {'Host': 'data.usajobs.gov', 'User-Agent': cfg['email'], 'Authorization-Key': cfg['key']}
        for t in _terms(search):
            p = {'Keyword': t, 'ResultsPerPage': 100, 'DatePosted': min(int(search.get('max_age_days') or 21), 60)}
            if cfg.get('location'):
                p['LocationName'] = cfg['location']
            r = http.get('https://data.usajobs.gov/api/search', params=p, headers=headers)
            if r.status_code in (401, 403):
                raise ValueError('USAJOBS rejected the email / key')
            r.raise_for_status()
            for it in (r.json().get('SearchResult') or {}).get('SearchResultItems', []):
                d = it.get('MatchedObjectDescriptor') or {}
                pay = (d.get('PositionRemuneration') or [{}])[0]
                det = (d.get('UserArea') or {}).get('Details') or {}
                desc = '\n\n'.join(filter(None, [det.get('JobSummary', ''), '\n'.join(det.get('MajorDuties') or []), d.get('QualificationSummary', '')]))
                loc = d.get('PositionLocationDisplay', '')
                out.append(Job('usajobs', str(it.get('MatchedObjectId') or d.get('PositionID')), d.get('PositionTitle', ''),
                               d.get('OrganizationName', ''), d.get('PositionURI', ''), location=loc, description=desc,
                               remote=True if mentions_remote(loc) else None,
                               salary=money(pay.get('MinimumRange'), pay.get('MaximumRange'), 'USD', (pay.get('RateIntervalCode') or '').lower()),
                               salary_min=float(pay['MinimumRange']) if pay.get('MinimumRange') else None,
                               salary_max=float(pay['MaximumRange']) if pay.get('MaximumRange') else None,
                               posted=iso(d.get('PublicationStartDate'))))
        return out


class Jooble(Source):
    key, label, site = 'jooble', 'Jooble', 'https://jooble.org'
    about = 'Aggregator in ~70 countries. Free key at jooble.org/api/about. Descriptions are short snippets.'
    fields = (('key', 'API key', 'secret'), ('location', 'Location (optional)', 'text'))
    needs = ('key',)

    def fetch(self, cfg, search, http):
        out = []
        for t in _terms(search):
            r = http.post(f"https://jooble.org/api/{cfg['key']}", json={'keywords': t, 'location': cfg.get('location', ''), 'page': '1'})
            if r.status_code in (401, 403):
                raise ValueError('Jooble rejected the key')
            r.raise_for_status()
            for j in r.json().get('jobs', []):
                loc = j.get('location', '')
                out.append(Job('jooble', str(j.get('id') or j.get('link')), html_text(j.get('title')), j.get('company', ''), j.get('link', ''),
                               location=loc, description=html_text(j.get('snippet')), remote=True if mentions_remote(loc, j.get('title')) else None,
                               salary=j.get('salary') or '', posted=iso(j.get('updated')), tags=[j.get('type') or '']))
        return out
