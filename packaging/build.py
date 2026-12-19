"""Build the desktop app with PyInstaller for the current OS:  python packaging/build.py

Output in dist/:
  Windows  dist/Job Seeker/Job Seeker.exe (a folder; packaging/windows/installer.iss turns it into the setup wizard)
  macOS    dist/Job Seeker.app
  Linux    dist/job-seeker (one file)

Windows builds are folders, not one self-extracting exe, and are not UPX-compressed: both make antivirus
programs far less likely to flag the app. The exe carries version and publisher details.
"""
import os
import re
import sys

import PyInstaller.__main__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, 'packaging', 'brand')
BUILD = os.path.join(ROOT, 'build')
sep = os.pathsep
VERSION = re.search(r"__version__ = '([^']+)'", open(os.path.join(ROOT, 'app', 'version.py')).read()).group(1)
WIN, MAC = sys.platform == 'win32', sys.platform == 'darwin'
NAME = 'Job Seeker' if (WIN or MAC) else 'job-seeker'


def windows_version_file():
    nums = (re.findall(r'\d+', VERSION) + ['0'] * 4)[:4]
    tup = ', '.join(nums)
    dotted = '.'.join(nums)
    path = os.path.join(BUILD, 'version_info.txt')
    os.makedirs(BUILD, exist_ok=True)
    fields = {'CompanyName': 'horlesq (open source)', 'FileDescription': 'Job Seeker', 'FileVersion': dotted, 'InternalName': 'Job Seeker',
              'LegalCopyright': 'MIT License, github.com/horlesq/job-seeker', 'OriginalFilename': 'Job Seeker.exe', 'ProductName': 'Job Seeker',
              'ProductVersion': VERSION}
    strings = ',\n'.join(f"          StringStruct('{k}', '{v}')" for k, v in fields.items())
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
{strings}])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""")
    return path


args = [
    os.path.join(ROOT, 'desktop.py'), '--name', NAME, '--noconfirm', '--clean', '--noupx',
    '--add-data', f"{os.path.join(ROOT, 'app', 'templates')}{sep}app/templates",
    '--add-data', f"{os.path.join(ROOT, 'app', 'static')}{sep}app/static",
    '--collect-submodules', 'uvicorn', '--collect-submodules', 'pystray', '--collect-submodules', 'app',
    '--collect-data', 'docx', '--collect-data', 'fpdf',   # python-docx's blank template, fpdf2's font metrics
    '--hidden-import', 'apscheduler.triggers.cron', '--hidden-import', 'apscheduler.triggers.interval',
    '--distpath', os.path.join(ROOT, 'dist'), '--workpath', BUILD, '--specpath', BUILD,
]
if WIN:
    args += ['--windowed', '--onedir', '--icon', os.path.join(BRAND, 'icon.ico'), '--version-file', windows_version_file()]
elif MAC:
    args += ['--windowed', '--onedir', '--icon', os.path.join(BRAND, 'icon.icns'), '--osx-bundle-identifier', 'dev.horly.job-seeker']
else:
    args += ['--onefile']
PyInstaller.__main__.run(args)

if MAC:   # version in the app's Info.plist
    import plistlib
    plist = os.path.join(ROOT, 'dist', 'Job Seeker.app', 'Contents', 'Info.plist')
    with open(plist, 'rb') as f:
        info = plistlib.load(f)
    info.update(CFBundleShortVersionString=VERSION, CFBundleVersion=VERSION, CFBundleDisplayName='Job Seeker', NSHumanReadableCopyright='MIT License')
    with open(plist, 'wb') as f:
        plistlib.dump(info, f)
print(f'built Job Seeker {VERSION}')
