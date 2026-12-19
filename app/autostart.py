"""Start the desktop app when the user logs in (Windows Run key, macOS LaunchAgent, Linux XDG autostart)."""
import os
import plistlib
import sys
from pathlib import Path

NAME = 'job-seeker'        # file names (LaunchAgent, .desktop)
RUN_VALUE = 'Job Seeker'   # Windows Run key value (the installer uses the same)
OLD_RUN_VALUES = ('job-seeker',)


def _command():
    """How to start this app again: the frozen executable, or python + the launcher script."""
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--background']
    return [sys.executable, str(Path(__file__).resolve().parent.parent / 'desktop.py'), '--background']


def _mac_plist():
    return Path.home() / 'Library' / 'LaunchAgents' / f'dev.horly.{NAME}.plist'


def _linux_desktop():
    return Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'autostart' / f'{NAME}.desktop'


def is_enabled():
    if sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as k:
                winreg.QueryValueEx(k, RUN_VALUE)
                return True
        except OSError:
            return False
    if sys.platform == 'darwin':
        return _mac_plist().exists()
    return _linux_desktop().exists()


def enable():
    cmd = _command()
    if sys.platform == 'win32':
        import subprocess
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run', 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
    elif sys.platform == 'darwin':
        p = _mac_plist()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, 'wb') as f:
            plistlib.dump({'Label': f'dev.horly.{NAME}', 'ProgramArguments': cmd, 'RunAtLoad': True, 'ProcessType': 'Interactive'}, f)
    else:
        p = _linux_desktop()
        p.parent.mkdir(parents=True, exist_ok=True)
        exe = ' '.join(f'"{c}"' if ' ' in c else c for c in cmd)
        p.write_text(f'[Desktop Entry]\nType=Application\nName=Job Seeker\nComment=Daily job search\nExec={exe}\nX-GNOME-Autostart-enabled=true\nTerminal=false\n')


def disable():
    if sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run', 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, RUN_VALUE)
        except OSError:
            pass
    elif sys.platform == 'darwin':
        _mac_plist().unlink(missing_ok=True)
    else:
        _linux_desktop().unlink(missing_ok=True)


def migrate():
    """Move a start-at-login entry from an older version (other name, or the old exe path) to this copy."""
    if sys.platform != 'win32':
        if is_enabled():
            enable()   # rewrite with the current path
        return
    import winreg
    was_on = is_enabled()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run', 0,
                        winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
        for old in OLD_RUN_VALUES:
            try:
                winreg.QueryValueEx(k, old)
                winreg.DeleteValue(k, old)
                was_on = True
            except OSError:
                pass
    if was_on:
        enable()
