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
    d.rounded_rectangle((2, 2, 62, 62), radius=15, fill=(15, 15, 18, 255))   # the app mark: a small fit meter
    d.rounded_rectangle((16, 34, 23, 48), radius=2, fill=(255, 255, 255, 255))
    d.rounded_rectangle((28, 26, 35, 48), radius=2, fill=(255, 255, 255, 255))
    d.rounded_rectangle((40, 16, 47, 48), radius=2, fill=(63, 203, 140, 255))
    return img


SERVER_ERROR = []
LOG = None


def setup_log():
    """A build without a console (Windows/macOS) has no stdout/stderr: send output to a log file."""
    global LOG
    LOG = data_dir() / 'job-seeker.log'
    try:
        if LOG.exists() and LOG.stat().st_size > 2_000_000:
            LOG.replace(LOG.with_suffix('.old.log'))
    except OSError:
        pass
    if sys.stdout is None or sys.stderr is None or getattr(sys, 'frozen', False):
        f = open(LOG, 'a', encoding='utf-8', buffering=1)
        sys.stdout, sys.stderr = f, f
    print(f'--- {time.strftime("%Y-%m-%d %H:%M:%S")} job-seeker starting (pid {os.getpid()})')


def show_error(msg):
    print('ERROR:', msg)
    try:
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, 'job-seeker', 0x10)
        elif sys.platform == 'darwin':
            subprocess.run(['osascript', '-e', f'display alert "job-seeker" message {json_str(msg)} as critical'], timeout=120)
    except Exception:
        pass


def json_str(s):
    import json
    return json.dumps(s)


def single_instance():
    """An exclusive lock on a file in the data folder; None when another copy holds it."""
    f = open(data_dir() / 'app.lock', 'a+')
    try:
        if sys.platform == 'win32':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def serve():
    try:
        import uvicorn
        from app.main import app
        # log_config=None: uvicorn's default log setup fails when there is no console
        uvicorn.run(app, host='127.0.0.1', port=PORT, log_level='warning', log_config=None)
    except BaseException as e:   # SystemExit too (e.g. port taken)
        import traceback
        traceback.print_exc()
        SERVER_ERROR.append(f'{e.__class__.__name__}: {e}')


def wait_until_up(seconds):
    end = time.time() + seconds
    while time.time() < end:
        if already_running():
            return True
        if SERVER_ERROR:
            return False
        time.sleep(0.25)
    return already_running()


def main():
    background = '--background' in sys.argv
    setup_log()
    lock = single_instance()
    if lock is None:   # another copy is running (or still starting): show its window and leave
        if wait_until_up(60) and not background:
            open_window()
        return
    if already_running():
        if not background:
            open_window()
        return
    if not port_free():
        show_error(f'Port {PORT} is used by another program, so job-seeker cannot start.\n\nClose that program, or set the JOB_SEEKER_PORT environment variable to a free port.')
        sys.exit(1)
    os.environ.setdefault('DATA_DIR', str(data_dir()))
    os.environ.setdefault('JOB_SEEKER_DESKTOP', '1')
    os.environ.setdefault('JOB_SEEKER_APP_URL', URL)

    threading.Thread(target=serve, daemon=True).start()
    if not wait_until_up(90):   # the first start can be slow while antivirus scans the files
        show_error('job-seeker could not start.\n\n' + (SERVER_ERROR[0] if SERVER_ERROR else 'The app did not answer within 90 seconds.')
                   + f'\n\nDetails are in {LOG}')
        sys.exit(1)
    print(f'serving on {URL}')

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
