"""Aggregators with free API keys. They search by keyword, so the app sends your keywords."""
import datetime as dt

from .base import USER_AGENT, Job, Source, html_text, iso, mentions_remote, money

MAX_TERMS = 5  # one call per keyword, at most this many


def _terms(search):
    return (search.get('keywords') or [''])[:MAX_TERMS]


def _where(cfg, search, name='location'):
    """The source's own location setting, else the first place the user listed under Search."""
    return (cfg.get(name) or '').strip() or next((l.strip() for l in search.get('locations') or [] if l.strip()), '')

WHERE = 'City or region (empty = the first place under Search)'


class Adzuna(Source):
    key, label, site = 'adzuna', 'Adzuna', 'https://www.adzuna.com'
    tag = '19 countries'
    about = ('Every field in the UK, US, Canada, Australia, Germany, France, the Netherlands, Poland, Italy, Spain and more. '
             'Free key at developer.adzuna.com. Descriptions are short snippets.')
    fields = (('app_id', 'App ID', 'text'), ('app_key', 'App key', 'secret'),
              ('country', 'Country code: gb, us, ca, au, de, fr, nl, pl, it, es, at, be, ch, in, sg, nz, za, br, mx', 'text'), ('where', WHERE, 'text'))
    needs = ('app_id', 'app_key')

    def fetch(self, cfg, search, http):
        out = []
        country = (cfg.get('country') or 'us').lower().strip()
        for t in _terms(search):
            p = {'app_id': cfg['app_id'], 'app_key': cfg['app_key'], 'results_per_page': 50, 'what': t,
                 'max_days_old': search.get('max_age_days') or 21, 'content-type': 'application/json'}
            if _where(cfg, search, 'where'):
                p['where'] = _where(cfg, search, 'where')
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
    tag = 'US government'
    about = 'US federal jobs in every field. Free key at developer.usajobs.gov (the email you registered goes in the request header).'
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
    tag = '~70 countries'
    about = 'Every field in about 70 countries, including Romania and most of Europe. Free key at jooble.org/api/about. Descriptions are short snippets.'
    fields = (('key', 'API key', 'secret'), ('location', WHERE, 'text'))
    needs = ('key',)

    def fetch(self, cfg, search, http):
        out = []
        for t in _terms(search):
            r = http.post(f"https://jooble.org/api/{cfg['key']}", json={'keywords': t, 'location': _where(cfg, search), 'page': '1'})
            if r.status_code in (401, 403):
                raise ValueError('Jooble rejected the key')
            r.raise_for_status()
            for j in r.json().get('jobs', []):
                loc = j.get('location', '')
                out.append(Job('jooble', str(j.get('id') or j.get('link')), html_text(j.get('title')), j.get('company', ''), j.get('link', ''),
                               location=loc, description=html_text(j.get('snippet')), remote=True if mentions_remote(loc, j.get('title')) else None,
                               salary=j.get('salary') or '', posted=iso(j.get('updated')), tags=[j.get('type') or '']))
        return out


class Careerjet(Source):
    key, label, site = 'careerjet', 'Careerjet', 'https://www.careerjet.com'
    tag = '90+ countries'
    about = ('Every field in over 90 countries and languages. Free API key from a Careerjet publisher account '
             '(careerjet.com/partners/api). Descriptions are short snippets.')
    fields = (('key', 'API key', 'secret'), ('locale', 'Country and language: ro_RO, en_GB, en_US, de_DE, fr_FR, es_ES, it_IT, pl_PL...', 'text'),
              ('location', WHERE, 'text'))
    needs = ('key',)

    def fetch(self, cfg, search, http):
        out = []
        where = _where(cfg, search)
        for t in _terms(search):
            p = {'locale_code': (cfg.get('locale') or 'en_GB').strip(), 'keywords': t, 'page_size': 100, 'sort': 'date', 'fragment_size': 600,
                 'user_ip': '127.0.0.1', 'user_agent': USER_AGENT}
            if where:
                p['location'] = where
            r = http.get('https://search.api.careerjet.net/v4/query', params=p, auth=(cfg['key'], ''))
            if r.status_code in (401, 403):
                raise ValueError('Careerjet rejected the API key')
            if r.status_code == 400:
                raise ValueError(f"Careerjet does not support the locale \"{p['locale_code']}\"")
            r.raise_for_status()
            data = r.json()
            if data.get('type') == 'LOCATIONS':
                options = ', '.join((data.get('locations') or [])[:5])
                raise ValueError(f'Careerjet does not know the place "{where}"' + (f'; did you mean: {options}?' if options else ''))
            for j in data.get('jobs') or []:
                loc = j.get('locations', '')
                yearly = j.get('salary_type') == 'Y'
                out.append(Job('careerjet', j.get('url', ''), html_text(j.get('title')), j.get('company', ''), j.get('url', ''), location=loc,
                               description=html_text(j.get('description')), remote=True if mentions_remote(loc, j.get('title')) else None,
                               salary=j.get('salary') or '', salary_min=j.get('salary_min') if yearly else None,
                               salary_max=j.get('salary_max') if yearly else None, posted=iso(j.get('date'))))
        return out


class Reed(Source):
    key, label, site = 'reed', 'Reed', 'https://www.reed.co.uk'
    tag = 'UK'
    about = 'Every field in the UK. Free key at reed.co.uk/developers/jobseeker.'
    fields = (('key', 'API key', 'secret'), ('location', 'Town or city (empty = the first place under Search)', 'text'))
    needs = ('key',)

    def fetch(self, cfg, search, http):
        out = []
        where = _where(cfg, search)
        for t in _terms(search):
            p = {'keywords': t, 'resultsToTake': 100}
            if where:
                p.update(locationName=where, distanceFromLocation=15)
            r = http.get('https://www.reed.co.uk/api/1.0/search', params=p, auth=(cfg['key'], ''))
            if r.status_code in (401, 403):
                raise ValueError('Reed rejected the API key')
            r.raise_for_status()
            for j in r.json().get('results') or []:
                try:
                    posted = dt.datetime.strptime(j.get('date') or '', '%d/%m/%Y').date().isoformat()
                except ValueError:
                    posted = None
                loc = j.get('locationName', '')
                out.append(Job('reed', str(j.get('jobId')), j.get('jobTitle', ''), j.get('employerName', ''), j.get('jobUrl', ''), location=loc,
                               description=html_text(j.get('jobDescription')), remote=True if mentions_remote(loc, j.get('jobTitle')) else None,
                               salary=money(j.get('minimumSalary'), j.get('maximumSalary'), j.get('currency') or 'GBP'),
                               salary_min=j.get('minimumSalary') or None, salary_max=j.get('maximumSalary') or None, posted=posted))
        return out
