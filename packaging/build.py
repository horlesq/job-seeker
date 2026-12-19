"""Build the desktop app with PyInstaller for the current OS:  python packaging/build.py
Output in dist/: job-seeker.exe (Windows), job-seeker.app (macOS), job-seeker (Linux)."""
import os
import sys

import PyInstaller.__main__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sep = os.pathsep
args = [
    os.path.join(ROOT, 'desktop.py'), '--name', 'job-seeker', '--noconfirm', '--clean',
    '--add-data', f"{os.path.join(ROOT, 'app', 'templates')}{sep}app/templates",
    '--add-data', f"{os.path.join(ROOT, 'app', 'static')}{sep}app/static",
    '--collect-submodules', 'uvicorn', '--collect-submodules', 'pystray', '--collect-submodules', 'app',
    '--collect-data', 'docx', '--collect-data', 'fpdf',   # python-docx's blank template, fpdf2's font metrics
    '--hidden-import', 'apscheduler.triggers.cron', '--hidden-import', 'apscheduler.triggers.interval',
    '--distpath', os.path.join(ROOT, 'dist'), '--workpath', os.path.join(ROOT, 'build'), '--specpath', os.path.join(ROOT, 'build'),
]
if sys.platform in ('win32', 'darwin'):
    args.append('--windowed')        # no console window; the app lives in the tray
if sys.platform == 'darwin':
    args += ['--osx-bundle-identifier', 'dev.horly.job-seeker']
args.append('--onefile' if sys.platform != 'darwin' else '--onedir')
PyInstaller.__main__.run(args)
