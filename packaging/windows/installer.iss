; Job Seeker setup for Windows (Inno Setup 6). Built in CI:
;   iscc /DAppVersion=0.3.0 packaging\windows\installer.iss
; Installs for the current user only (no admin prompt) into %LOCALAPPDATA%\Programs\Job Seeker.
; The app updates itself by running a newer copy of this setup with /SILENT /RELAUNCH=1.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Job Seeker"
#define AppExe "Job Seeker.exe"
#define Repo "https://github.com/horlesq/job-seeker"

[Setup]
AppId={{5999B6F3-5264-4A8D-93ED-960ECE73C52F}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=horlesq (open source)
AppPublisherURL={#Repo}
AppSupportURL={#Repo}/issues
AppUpdatesURL={#Repo}/releases
AppCopyright=MIT License
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} setup
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=Job-Seeker-Setup-{#AppVersion}
SetupIconFile=..\brand\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardSizePercent=110
WizardImageFile=..\brand\wizard-large-1.bmp,..\brand\wizard-large-2.bmp
WizardSmallImageFile=..\brand\wizard-small-1.bmp,..\brand\wizard-small-2.bmp
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel2=This will install [name/ver] on your computer.%n%nJob Seeker searches job boards every day, scores each job against your resume with the AI you choose, and writes drafts you review and send yourself. Your resume and settings stay on this computer.
FinishedLabel=Job Seeker is installed. It lives in the system tray (bottom right, near the clock) and opens in its own window.

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "&Start Job Seeker when I log in, so the daily search runs in the background"; GroupDescription: "Daily search:"

[Files]
Source: "..\..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; files of the previous version, so nothing stale is left behind
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "Your daily job search"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"" --background"; Tasks: autostart; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "job-seeker"; Flags: deletevalue uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "Open Job Seeker now"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: Relaunch

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM ""{#AppExe}"""; Flags: runhidden; RunOnceId: "StopApp"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
function Relaunch: Boolean;
begin
  { the app's own updater passes /RELAUNCH=1 so the new version starts after a silent update }
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { close a running copy (this version or the old single-file job-seeker.exe) so its files can be replaced }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "{#AppExe}"', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "job-seeker.exe"', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(800);
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
  begin
    Data := ExpandConstant('{userappdata}\job-seeker');
    if DirExists(Data) then
      if MsgBox('Also delete your Job Seeker data (resumes, settings, saved jobs and drafts)?' + #13#10#13#10 +
                'Choose No to keep it for a later reinstall.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(Data, True, True, True);
  end;
end;
