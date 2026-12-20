"""Shared pieces for job sources."""
import datetime as dt
import html
import re
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime

import httpx

from ..version import __version__

USER_AGENT = f'job-seeker/{__version__} (self-hosted; +https://github.com/horlesq/job-seeker)'


@dataclass
class Job:
    source: str
    external_id: str
    title: str
    company: str
    url: str
    location: str = ''
    description: str = ''
    remote: bool | None = None
    salary: str = ''
    salary_min: float | None = None
    salary_max: float | None = None
    posted: str | None = None       # ISO date (YYYY-MM-DD...)
    tags: list = field(default_factory=list)


class Source:
    key = ''
    label = ''
    about = ''           # one line for the settings page
    tag = ''             # short coverage label shown next to the name
    site = ''            # link back (some boards ask for attribution)
    fields = ()          # extra settings: (name, label, kind) kind = text | secret | list
    needs = ()           # settings that must be filled before it can run
    min_hours = 3        # don't call the board more often than this (their limits)

    def fetch(self, cfg: dict, search: dict, http: httpx.Client) -> list[Job]:
        raise NotImplementedError


def client():
    return httpx.Client(headers={'User-Agent': USER_AGENT, 'Accept': 'application/json, */*'}, timeout=40, follow_redirects=True)


_BLOCK = re.compile(r'<\s*(br|/p|/div|/li|/h[1-6]|/tr)\b[^>]*>', re.I)
_LI = re.compile(r'<\s*li\b[^>]*>', re.I)
_TAG = re.compile(r'<[^>]+>')


def html_text(s: str | None) -> str:
    """HTML to readable plain text with line breaks kept."""
    if not s:
        return ''
    s = html.unescape(s) if '&lt;' in s else s   # some APIs send escaped HTML
    s = re.sub(r'<(script|style)\b.*?</\1>', ' ', s, flags=re.I | re.S)
    s = _LI.sub('\n• ', _BLOCK.sub('\n', s))
    s = html.unescape(_TAG.sub(' ', s))
    s = re.sub(r'[ \t ]+', ' ', s)
    s = re.sub(r' *\n *', '\n', s)
    return re.sub(r'\n{3,}', '\n\n', s).strip()


def iso(v) -> str | None:
    """Unix seconds / milliseconds, ISO strings or RFC 822 dates -> ISO string."""
    if v in (None, ''):
        return None
    try:
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            n = float(v)
            if n > 1e12:
                n /= 1000
            return dt.datetime.fromtimestamp(n, dt.timezone.utc).isoformat(timespec='seconds')
        if isinstance(v, str) and re.match(r'\d{4}-\d{2}-\d{2}', v):
            return v
        return parsedate_to_datetime(re.sub(r',(?=\S)', ', ', v)).isoformat(timespec='seconds')   # 'Wed,15 Nov' too
    except (ValueError, TypeError, OverflowError):
        return None


def money(lo, hi, cur='', per='') -> str:
    def f(x):
        x = float(x)
        return f'{x / 1000:.0f}k' if x >= 1000 else f'{x:.0f}'
    try:
        lo = float(lo) if lo not in (None, '', 0, '0') else None
        hi = float(hi) if hi not in (None, '', 0, '0') else None
    except (TypeError, ValueError):
        return ''
    if not lo and not hi:
        return ''
    rng = f'{f(lo)}–{f(hi)}' if lo and hi and lo != hi else f(lo or hi)
    return ' '.join(x for x in (cur, rng, per) if x).strip()


def mentions_remote(*texts) -> bool:
    return any(re.search(r'\bremote\b|\banywhere\b|work from home', t or '', re.I) for t in texts)
