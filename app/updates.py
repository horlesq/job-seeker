"""Update check against the GitHub releases of this project.

Every few hours (and at start) the app asks GitHub for the latest release. When it is newer, the UI shows a banner.
On the installed Windows app, "Update now" downloads the new installer, checks it against the release's
SHA256SUMS.txt, runs it silently and quits; the installer replaces the files and starts the app again.
On macOS, Linux and Docker the banner links to the release instead.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx

from . import config, db
from .sources.base import USER_AGENT
from .version import __version__

REPO = 'horlesq/job-seeker'
API = f'https://api.github.com/repos/{REPO}/releases/latest'
RELEASES = f'https://github.com/{REPO}/releases'
EVERY = 6 * 3600
SETUP = re.compile(r'^Job-Seeker-Setup-[\d.]+\.exe$')

on_found = []   # callbacks(version) when a newer release is seen for the first time (the desktop app notifies)
on_quit = []    # callbacks to quit the app so the installer can replace it
STATE = {'status': '', 'error': ''}   # '' | downloading | installing | error
_lock = threading.Lock()


def parse(v):
    nums = [int(x) for x in re.findall(r'\d+', (v or '0').split('-')[0])[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def check(force=False):
    """Ask GitHub for the latest release (at most every few hours unless forced). Returns the stored state."""
    st = db.kv_get('update', {}) or {}
    if not force and (not config.load()['updates']['check'] or time.time() - st.get('checked', 0) < EVERY):
        return st
    with _lock:
        try:
            r = httpx.get(API, headers={'Accept': 'application/vnd.github+json', 'User-Agent': USER_AGENT}, timeout=20, follow_redirects=True)
            r.raise_for_status()
            d = r.json()
            st = {**st, 'checked': time.time(), 'error': '', 'latest': str(d['tag_name']).lstrip('v'), 'url': d.get('html_url') or RELEASES,
                  'notes': (d.get('body') or '')[:3000], 'assets': {a['name']: a['browser_download_url'] for a in d.get('assets') or []}}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            st = {**st, 'checked': time.time(), 'error': f'{e.__class__.__name__}: {e}'[:200]}
        db.kv_set('update', st)
    new = available()
    if new and st.get('notified') != new['latest']:
        db.kv_set('update', {**st, 'notified': new['latest']})
        for cb in on_found:
            try:
                cb(new['latest'])
            except Exception:
                pass
    return st


def available():
    """The stored latest release when it is newer than this app, else None."""
    st = db.kv_get('update', {}) or {}
    if st.get('latest') and parse(st['latest']) > parse(__version__):
        return st
    return None


def installed_windows_app():
    """True for the Windows app installed by our installer (it can update itself)."""
    return sys.platform == 'win32' and getattr(sys, 'frozen', False) and any(Path(sys.executable).parent.glob('unins*.exe'))


def kind():
    """How this copy updates: 'installer' (Windows), 'download' (other desktop builds), 'source' (Docker / from source)."""
    if installed_windows_app():
        return 'installer'
    if getattr(sys, 'frozen', False):
        return 'download'
    return 'source'


def _setup_asset(st):
    return next(((n, u) for n, u in (st.get('assets') or {}).items() if SETUP.match(n)), (None, None))


def install():
    """Download, verify and run the new Windows installer in the background. Returns an error message or ''."""
    st = available()
    if not st:
        return 'You already have the latest version.'
    if kind() != 'installer':
        return 'This copy cannot update itself. Download the new version from the release page.'
    name, url = _setup_asset(st)
    sums = (st.get('assets') or {}).get('SHA256SUMS.txt')
    if not name or not sums:
        return 'The release has no Windows installer yet. Try again in a few minutes.'
    if STATE['status'] in ('downloading', 'installing'):
        return ''

    def work():
        try:
            STATE.update(status='downloading', error='')
            with httpx.Client(follow_redirects=True, timeout=120, headers={'User-Agent': USER_AGENT}) as c:
                expected = ''
                for line in c.get(sums).text.splitlines():
                    h, _, n = line.strip().partition(' ')
                    if n.strip().lstrip('*') == name:
                        expected = h.lower()
                path = os.path.join(tempfile.gettempdir(), name)
                digest = hashlib.sha256()
                with c.stream('GET', url) as r, open(path, 'wb') as f:
                    r.raise_for_status()
                    for chunk in r.iter_bytes(1 << 16):
                        f.write(chunk)
                        digest.update(chunk)
            if not expected or digest.hexdigest() != expected:
                raise ValueError('the download does not match the checksum published with the release')
            STATE.update(status='installing')
            flags = getattr(subprocess, 'DETACHED_PROCESS', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
            subprocess.Popen([path, '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/RELAUNCH=1'], creationflags=flags, close_fds=True)
            time.sleep(1.5)
            for cb in on_quit:
                cb()
        except Exception as e:   # shown on the update page
            STATE.update(status='error', error=f'{e.__class__.__name__}: {e}'[:300])

    threading.Thread(target=work, daemon=True).start()
    return ''
