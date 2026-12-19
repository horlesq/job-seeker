"""Registry of job sources. To add one: subclass Source in a module here and list it below."""
from .ats import Ashby, Greenhouse, Lever, Workable
from .base import Job, Source, client
from .boards import Arbeitnow, HackerNews, Himalayas, RemoteOK, Remotive, WeWorkRemotely
from .keyed import Adzuna, Jooble, USAJobs

ALL: dict[str, Source] = {s.key: s for s in (
    Remotive(), RemoteOK(), WeWorkRemotely(), Himalayas(), Arbeitnow(), HackerNews(),
    Greenhouse(), Lever(), Ashby(), Workable(),
    Adzuna(), USAJobs(), Jooble(),
)}

GROUPS = (
    ('Remote job boards', 'Free, no account needed.', ('remotive', 'remoteok', 'weworkremotely', 'himalayas', 'arbeitnow', 'hn')),
    ('Company careers pages', 'Follow specific companies. Add the board name from their careers page URL.', ('greenhouse', 'lever', 'ashby', 'workable')),
    ('Aggregators with a free key', 'Search the big boards by your keywords. Each needs a free developer key.', ('adzuna', 'usajobs', 'jooble')),
)

__all__ = ['ALL', 'GROUPS', 'Job', 'Source', 'client']
