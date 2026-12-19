"""Free public job boards with open APIs or feeds (no key needed)."""
import re
import xml.etree.ElementTree as ET

from .base import Job, Source, html_text, iso, mentions_remote, money


class Remotive(Source):
    key, label, site = 'remotive', 'Remotive', 'https://remotive.com'
    tag = 'Remote'
    about = 'Remote jobs: tech, marketing, sales, customer support, design, HR, finance. Public API (asks for at most a few calls a day).'
    min_hours = 6

    def fetch(self, cfg, search, http):
        r = http.get('https://remotive.com/api/remote-jobs')
        r.raise_for_status()
        out = []
        for j in r.json().get('jobs', []):
            out.append(Job('remotive', str(j['id']), j.get('title', ''), j.get('company_name', ''), j.get('url', ''),
                           location=j.get('candidate_required_location') or 'Remote', description=html_text(j.get('description')),
                           remote=True, salary=j.get('salary') or '', posted=iso(j.get('publication_date')),
                           tags=[j.get('category', '')] + list(j.get('tags') or [])))
        return out


class RemoteOK(Source):
    key, label, site = 'remoteok', 'Remote OK', 'https://remoteok.com'
    tag = 'Remote · mostly tech'
    about = 'Remote jobs. Public API; Remote OK asks to be credited as the source (the app links back).'
    min_hours = 6

    def fetch(self, cfg, search, http):
        r = http.get('https://remoteok.com/api')
        r.raise_for_status()
        out = []
        for j in r.json():
            if not isinstance(j, dict) or 'id' not in j or 'position' not in j:
                continue  # the first item is the legal notice
            out.append(Job('remoteok', str(j['id']), j.get('position', ''), j.get('company', ''), j.get('url') or j.get('apply_url', ''),
                           location=j.get('location') or 'Remote', description=html_text(j.get('description')), remote=True,
                           salary=money(j.get('salary_min'), j.get('salary_max'), 'USD'), salary_min=j.get('salary_min') or None,
                           salary_max=j.get('salary_max') or None, posted=iso(j.get('epoch') or j.get('date')), tags=j.get('tags') or []))
        return out


class WeWorkRemotely(Source):
    key, label, site = 'weworkremotely', 'We Work Remotely', 'https://weworkremotely.com'
    tag = 'Remote'
    about = 'Remote jobs (tech, design, sales, marketing, support) from the public RSS feed.'
    min_hours = 6

    def fetch(self, cfg, search, http):
        r = http.get('https://weworkremotely.com/remote-jobs.rss')
        r.raise_for_status()
        out = []
        for it in ET.fromstring(r.content).iter('item'):
            t = (it.findtext('title') or '').strip()
            company, _, title = t.partition(': ')
            if not title:
                company, title = '', t
            link = (it.findtext('link') or '').strip()
            out.append(Job('weworkremotely', (it.findtext('guid') or link).strip(), title, company, link,
                           location=(it.findtext('region') or 'Remote').strip(), description=html_text(it.findtext('description')),
                           remote=True, posted=iso(it.findtext('pubDate')), tags=[(it.findtext('category') or '').strip()]))
        return out


class Himalayas(Source):
    key, label, site = 'himalayas', 'Himalayas', 'https://himalayas.app'
    tag = 'Remote'
    about = 'Remote jobs in many fields, with salary and seniority data. Public API.'
    min_hours = 6
    pages = 5

    def fetch(self, cfg, search, http):
        out = []
        for page in range(self.pages):
            r = http.get('https://himalayas.app/jobs/api', params={'limit': 20, 'offset': page * 20})
            if r.status_code == 429:
                break
            r.raise_for_status()
            jobs = r.json().get('jobs', [])
            for j in jobs:
                loc = ', '.join(j.get('locationRestrictions') or []) or 'Remote (anywhere)'
                out.append(Job('himalayas', str(j.get('guid') or j.get('applicationLink')), j.get('title', ''), j.get('companyName', ''),
                               j.get('applicationLink') or j.get('guid', ''), location=loc,
                               description=html_text(j.get('description')) or j.get('excerpt', ''), remote=True,
                               salary=money(j.get('minSalary'), j.get('maxSalary'), j.get('currency') or ''),
                               salary_min=j.get('minSalary') or None, salary_max=j.get('maxSalary') or None,
                               posted=iso(j.get('pubDate')), tags=list(j.get('categories') or []) + list(j.get('seniority') or [])))
            if len(jobs) < 20:
                break
        return out


class Arbeitnow(Source):
    key, label, site = 'arbeitnow', 'Arbeitnow', 'https://www.arbeitnow.com'
    tag = 'Europe'
    about = 'Jobs in Europe, mostly Germany, in many fields (many in English). Public API.'
    pages = 3

    def fetch(self, cfg, search, http):
        out = []
        url = 'https://www.arbeitnow.com/api/job-board-api'
        for _ in range(self.pages):
            r = http.get(url)
            r.raise_for_status()
            data = r.json()
            for j in data.get('data', []):
                out.append(Job('arbeitnow', j.get('slug') or j.get('url'), j.get('title', ''), j.get('company_name', ''), j.get('url', ''),
                               location=j.get('location', ''), description=html_text(j.get('description')), remote=bool(j.get('remote')),
                               posted=iso(j.get('created_at')), tags=list(j.get('tags') or []) + list(j.get('job_types') or [])))
            url = (data.get('links') or {}).get('next')
            if not url:
                break
        return out


class Jobicy(Source):
    key, label, site = 'jobicy', 'Jobicy', 'https://jobicy.com'
    tag = 'Remote'
    about = 'Remote jobs in many fields: sales, support, healthcare, finance, education, marketing, tech. Public API; Jobicy asks to be credited (the app links back).'
    min_hours = 6

    def fetch(self, cfg, search, http):
        r = http.get('https://jobicy.com/api/v2/remote-jobs', params={'count': 100})
        r.raise_for_status()
        out = []
        for j in r.json().get('jobs') or []:
            per = {'year': 'yr', 'month': 'mo', 'hour': 'hr'}.get((j.get('salaryPeriod') or '').lower(), '')
            yearly = (j.get('salaryPeriod') or 'year').lower() in ('year', 'annual', 'yearly')
            out.append(Job('jobicy', str(j.get('id')), html_text(j.get('jobTitle')), j.get('companyName', ''), j.get('url', ''),
                           location=f"Remote ({j['jobGeo']})" if j.get('jobGeo') else 'Remote', description=html_text(j.get('jobDescription')) or j.get('jobExcerpt', ''),
                           remote=True, salary=money(j.get('salaryMin'), j.get('salaryMax'), j.get('salaryCurrency') or '', per),
                           salary_min=(j.get('salaryMin') or None) if yearly else None, salary_max=(j.get('salaryMax') or None) if yearly else None,
                           posted=iso(j.get('pubDate')), tags=list(j.get('jobIndustry') or []) + list(j.get('jobType') or [])))
        return out


ROLE_WORDS = re.compile(r'engineer|developer|designer|manager|scientist|analyst|architect|lead|director|devops|sre|'
                        r'product|marketing|sales|recruiter|writer|intern|founding|full[- ]?stack|front[- ]?end|back[- ]?end|data|ml|ai\b', re.I)


class HackerNews(Source):
    key, label, site = 'hn', 'Hacker News: Who is hiring', 'https://news.ycombinator.com'
    tag = 'Tech only'
    about = "This month's \"Ask HN: Who is hiring?\" thread (each top-level comment is a job), via the Algolia HN API."
    min_hours = 12

    def fetch(self, cfg, search, http):
        r = http.get('https://hn.algolia.com/api/v1/search_by_date', params={'tags': 'story,author_whoishiring', 'hitsPerPage': 10})
        r.raise_for_status()
        story = next((h for h in r.json().get('hits', []) if 'who is hiring' in (h.get('title') or '').lower()), None)
        if not story:
            return []
        r = http.get(f"https://hn.algolia.com/api/v1/items/{story['objectID']}")
        r.raise_for_status()
        out = []
        for c in r.json().get('children', []):
            text = html_text(c.get('text'))
            if not text:
                continue
            first = text.split('\n', 1)[0]
            parts = [p.strip() for p in first.split('|') if p.strip()]
            if len(parts) < 2:
                continue  # not in the usual "Company | Role | Location" shape
            company = parts[0][:80]
            role = next((p for p in parts[1:] if ROLE_WORDS.search(p)), parts[1])
            loc = next((p for p in parts[1:] if p is not role and (mentions_remote(p) or re.search(r'onsite|on-site|hybrid|,', p, re.I))), '')
            out.append(Job('hn', str(c['id']), role[:140], company, f"https://news.ycombinator.com/item?id={c['id']}",
                           location=loc[:120], description=text, remote=True if mentions_remote(first) else None, posted=iso(c.get('created_at'))))
        return out
