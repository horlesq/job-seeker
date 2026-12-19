"""Company careers pages hosted on applicant tracking systems with public job-board APIs.
The user lists the companies (their board name, e.g. `stripe` for boards.greenhouse.io/stripe)."""
from .base import Job, Source, html_text, iso, mentions_remote, money

LIST_FIELD = (('companies', 'Company board names, one per line', 'list'),)


def _pretty(slug):
    return slug.replace('-', ' ').replace('_', ' ').title()


class Greenhouse(Source):
    key, label, site = 'greenhouse', 'Greenhouse company boards', 'https://www.greenhouse.com'
    about = 'Careers pages on Greenhouse. Board name = the part after boards.greenhouse.io/ (or job-boards.greenhouse.io/).'
    fields, needs = LIST_FIELD, ('companies',)
    min_hours = 1

    def fetch(self, cfg, search, http):
        out = []
        for co in cfg.get('companies', []):
            r = http.get(f'https://boards-api.greenhouse.io/v1/boards/{co}/jobs', params={'content': 'true'})
            if r.status_code == 404:
                raise ValueError(f'Greenhouse board "{co}" not found')
            r.raise_for_status()
            for j in r.json().get('jobs', []):
                loc = (j.get('location') or {}).get('name', '')
                out.append(Job('greenhouse', f"{co}:{j['id']}", j.get('title', ''), j.get('company_name') or _pretty(co), j.get('absolute_url', ''),
                               location=loc, description=html_text(j.get('content')), remote=True if mentions_remote(loc) else None,
                               posted=iso(j.get('first_published') or j.get('updated_at'))))
        return out


class Lever(Source):
    key, label, site = 'lever', 'Lever company boards', 'https://www.lever.co'
    about = 'Careers pages on Lever. Board name = the part after jobs.lever.co/.'
    fields, needs = LIST_FIELD, ('companies',)
    min_hours = 1

    def fetch(self, cfg, search, http):
        out = []
        for co in cfg.get('companies', []):
            r = http.get(f'https://api.lever.co/v0/postings/{co}', params={'mode': 'json'})
            if r.status_code == 404:   # boards on Lever's EU instance
                r = http.get(f'https://api.eu.lever.co/v0/postings/{co}', params={'mode': 'json'})
            if r.status_code == 404:
                raise ValueError(f'Lever board "{co}" not found')
            r.raise_for_status()
            for j in r.json():
                cat = j.get('categories') or {}
                loc = cat.get('location') or ', '.join(cat.get('allLocations') or [])
                desc = '\n\n'.join(filter(None, [j.get('descriptionPlain', '')] + [f"{l.get('text', '')}\n{html_text(l.get('content'))}" for l in j.get('lists') or []] + [j.get('additionalPlain', '')]))
                sal = j.get('salaryRange') or {}
                wt = (j.get('workplaceType') or '').lower()
                out.append(Job('lever', f"{co}:{j['id']}", j.get('text', ''), _pretty(co), j.get('hostedUrl', ''), location=loc, description=desc,
                               remote=True if wt == 'remote' else False if wt in ('onsite', 'on-site') else (True if mentions_remote(loc) else None),
                               salary=money(sal.get('min'), sal.get('max'), sal.get('currency') or ''), salary_min=sal.get('min'), salary_max=sal.get('max'),
                               posted=iso(j.get('createdAt')), tags=[cat.get('team', ''), cat.get('commitment', '')]))
        return out


class Ashby(Source):
    key, label, site = 'ashby', 'Ashby company boards', 'https://www.ashbyhq.com'
    about = 'Careers pages on Ashby. Board name = the part after jobs.ashbyhq.com/.'
    fields, needs = LIST_FIELD, ('companies',)
    min_hours = 1

    def fetch(self, cfg, search, http):
        out = []
        for co in cfg.get('companies', []):
            r = http.get(f'https://api.ashbyhq.com/posting-api/job-board/{co}', params={'includeCompensation': 'true'})
            if r.status_code == 404:
                raise ValueError(f'Ashby board "{co}" not found')
            r.raise_for_status()
            for j in r.json().get('jobs', []):
                if j.get('isListed') is False:
                    continue
                comp = (j.get('compensation') or {}).get('compensationTierSummary') or ''
                out.append(Job('ashby', f"{co}:{j['id']}", j.get('title', ''), _pretty(co), j.get('jobUrl', ''), location=j.get('location', ''),
                               description=j.get('descriptionPlain') or html_text(j.get('descriptionHtml')), remote=bool(j.get('isRemote')),
                               salary=comp, posted=iso(j.get('publishedAt')), tags=[j.get('department', ''), j.get('employmentType', '')]))
        return out


class Workable(Source):
    key, label, site = 'workable', 'Workable company boards', 'https://www.workable.com'
    about = 'Careers pages on Workable. Board name = the part after apply.workable.com/.'
    fields, needs = LIST_FIELD, ('companies',)
    min_hours = 1

    def fetch(self, cfg, search, http):
        out = []
        for co in cfg.get('companies', []):
            r = http.get(f'https://apply.workable.com/api/v1/widget/accounts/{co}', params={'details': 'true'})
            if r.status_code == 404:
                raise ValueError(f'Workable board "{co}" not found')
            r.raise_for_status()
            data = r.json()
            for j in data.get('jobs', []):
                loc = ', '.join(x for x in (j.get('city'), j.get('state'), j.get('country')) if x)
                out.append(Job('workable', f"{co}:{j.get('shortcode')}", j.get('title', ''), data.get('name') or _pretty(co),
                               j.get('url') or j.get('application_url', ''), location=loc, description=html_text(j.get('description')),
                               remote=bool(j.get('telecommuting')), posted=iso(j.get('published_on') or j.get('created_at'))))
        return out
