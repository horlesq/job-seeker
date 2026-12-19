"""Registry of job sources. To add one: subclass Source in a module here and list it below."""
from .ats import Ashby, Greenhouse, Lever, Workable
from .base import Job, Source, client
from .boards import Arbeitnow, HackerNews, Himalayas, Jobicy, RemoteOK, Remotive, WeWorkRemotely
from .keyed import Adzuna, Careerjet, Jooble, Reed, USAJobs

ALL: dict[str, Source] = {s.key: s for s in (
    Jooble(), Careerjet(), Adzuna(), Reed(), USAJobs(),
    Jobicy(), Remotive(), Himalayas(), Arbeitnow(), WeWorkRemotely(), RemoteOK(), HackerNews(),
    Greenhouse(), Lever(), Ashby(), Workable(),
)}

GROUPS = (
    ('Job search engines', 'Every field, searched by your keywords near the places you listed. Each needs a free key. The best way to find on-site jobs.',
     ('jooble', 'careerjet', 'adzuna', 'reed', 'usajobs')),
    ('Free job boards', 'No account needed. Mostly remote jobs; strongest in office, sales, support and tech roles.',
     ('jobicy', 'remotive', 'himalayas', 'arbeitnow', 'weworkremotely', 'remoteok', 'hn')),
    ('Company careers pages', 'Follow specific employers that post on Greenhouse, Lever, Ashby or Workable. Add the board name from their careers page URL.',
     ('greenhouse', 'lever', 'ashby', 'workable')),
)

__all__ = ['ALL', 'GROUPS', 'Job', 'Source', 'client']
