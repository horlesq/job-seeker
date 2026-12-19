"""job-seeker desktop: runs the app in the background with a tray icon, opens it in its own window.

    python desktop.py               start (or bring up the window if it is already running)
    python desktop.py --background  start without opening the window (used at login)

The same FastAPI app as the Docker version, served on 127.0.0.1 only. Data lives in the user's app-data folder.
"""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

PORT = int(os.environ.get('JOB_SEEKER_PORT', '8484'))
URL = f'http://127.0.0.1:{PORT}'


def data_dir() -> Path:
    if sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData' / 'Roaming'))
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share'))
    d = base / 'job-seeker'
    d.mkdir(parents=True, exist_ok=True)
    return d


def already_running() -> bool:
    try:
        with urllib.request.urlopen(URL + '/healthz', timeout=2) as r:
            return r.read() == b'ok'
    except OSError:
        return False


def port_free() -> bool:
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', PORT)) != 0


def open_window(path='/'):
    """Edge or Chrome in app mode (own window, no tabs), else the default browser."""
    url = URL + path
    candidates = []
    if sys.platform == 'win32':
        pf = [os.environ.get(k, '') for k in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA')]
        candidates = [str(Path(p) / sub) for p in pf if p for sub in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe')]
    elif sys.platform == 'darwin':
        candidates = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
                      '/Applications/Chromium.app/Contents/MacOS/Chromium']
    else:
        candidates = [shutil.which(n) or '' for n in ('google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge')]
    for exe in candidates:
        if exe and Path(exe).exists():
            profile = data_dir() / 'window'   # own profile: the app window remembers its size, separate from your browsing
            try:
                subprocess.Popen([exe, f'--app={url}', f'--user-data-dir={profile}', '--window-size=1200,860', '--no-first-run'],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except OSError:
                continue
    webbrowser.open(url)


def tray_image():
    from PIL import Image, ImageDraw
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((6, 14, 58, 50), radius=4, fill=(251, 248, 241, 255), outline=(35, 32, 27, 255), width=3)
    d.line((12, 25, 52, 25), fill=(196, 81, 59, 255), width=3)
    d.line((12, 33, 40, 33), fill=(90, 82, 70, 255), width=2)
    d.ellipse((28, 40, 36, 48), fill=(35, 32, 27, 255))
    return img


def serve():
    import uvicorn
    from app.main import app
    uvicorn.run(app, host='127.0.0.1', port=PORT, log_level='warning')


def main():
    background = '--background' in sys.argv
    if already_running():
        if not background:
            open_window()
        return
    if not port_free():
        print(f'Port {PORT} is used by another program. Set JOB_SEEKER_PORT to a free port.', file=sys.stderr)
        sys.exit(1)
    os.environ.setdefault('DATA_DIR', str(data_dir()))
    os.environ.setdefault('JOB_SEEKER_DESKTOP', '1')
    os.environ.setdefault('JOB_SEEKER_APP_URL', URL)

    threading.Thread(target=serve, daemon=True).start()
    for _ in range(100):
        if already_running():
            break
        time.sleep(0.1)

    from app import autostart, config, pipeline
    first_launch = not (data_dir() / '.launched').exists()
    if first_launch:
        (data_dir() / '.launched').write_text('1')
        try:
            autostart.enable()   # on by default; the tray menu turns it off
        except OSError:
            pass
    if not background:
        open_window()

    try:
        import pystray
    except Exception as e:   # not installed, or no display / tray on this desktop
        print(f'job-seeker is running at {URL} (no tray icon: {e.__class__.__name__}). Press Ctrl+C to stop.')
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return

    def run_now(icon, item):
        if config.load()['setup_done'] and pipeline.start('tray'):
            icon.notify('Searching for new jobs…', 'job-seeker')
        else:
            open_window('/runs')

    def toggle_autostart(icon, item):
        (autostart.disable if autostart.is_enabled() else autostart.enable)()

    icon = pystray.Icon('job-seeker', tray_image(), 'job-seeker', menu=pystray.Menu(
        pystray.MenuItem('Open job-seeker', lambda i, it: open_window(), default=True),
        pystray.MenuItem('Search now', run_now),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Start when I log in', toggle_autostart, checked=lambda item: autostart.is_enabled()),
        pystray.MenuItem('Quit', lambda i, it: i.stop()),
    ))

    def on_finish(counts):   # native notification when a run finds matches
        if counts.get('matches'):
            n = counts['matches']
            try:
                icon.notify(f'{n} new job match{"es" if n != 1 else ""}. Click the tray icon to see them.', 'job-seeker')
            except Exception:
                pass
    pipeline.on_finish.append(on_finish)
    try:
        icon.run()
    except Exception as e:   # no tray available (some Linux desktops, or no display): keep serving
        print(f'job-seeker is running at {URL} (no tray icon: {e.__class__.__name__}). Press Ctrl+C to stop.')
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
