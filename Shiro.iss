#define Home GetEnv("USERPROFILE")
#define Python "C:\Python314"
#define Runtime Home + "\AppData\Local\Programs\Ollama\lib\ollama"
#define Blobs Home + "\.ollama\models\blobs"
#define Speech Home + "\.cache\huggingface\hub\models--Systran--faster-whisper-base.en\snapshots\3d3d5dee26484f91867d81cb899cfcf72b96be6c"
[Setup]
AppId=ShiroVoiceDesktop
AppName=Shiro
AppVersion=0.2.0
DefaultDirName={localappdata}\Programs\Shiro
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=ShiroSetup
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
Compression=zip/1
WizardStyle=modern
UninstallDisplayIcon={app}\Shiro.ico
[Files]
Source: "Shiro.ico"; DestDir: "{app}"
Source: "*.py"; Excludes: "test_*.py,smoke.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "talkbot.toml"; DestDir: "{app}"; Flags: onlyifdoesntexist
Source: "{#Python}\*.dll"; DestDir: "{app}"
Source: "{#Python}\python*.exe"; DestDir: "{app}"
Source: "{#Python}\LICENSE.txt"; DestDir: "{app}"
Source: "{#Python}\DLLs\*"; DestDir: "{app}\DLLs"; Flags: recursesubdirs
Source: "{#Python}\tcl\*"; DestDir: "{app}\tcl"; Flags: recursesubdirs
Source: "{#Python}\Lib\*"; DestDir: "{app}\Lib"; Excludes: "\site-packages,__pycache__,test,tests,ensurepip,idlelib"; Flags: recursesubdirs
Source: ".venv\Lib\site-packages\*"; DestDir: "{app}\Lib\site-packages"; Excludes: "__pycache__,*.pyc,*.log,\pip,\pip-*,\keyboard,\keyboard-*,\PyWin32.chm"; Flags: recursesubdirs
Source: "{#Runtime}\*"; DestDir: "{app}\engine"
Source: "{#Runtime}\cuda_v12\msvcp140*.dll"; DestDir: "{app}"
Source: "{#Speech}\*"; DestDir: "{app}\speech"; Flags: nocompression
Source: "{#Blobs}\sha256-889ea3b9143cdc32146c7d530ce5f3d452ec18069086f6f4167ce9ae72a9691f"; DestDir: "{app}\engine"; DestName: "prompt.gguf"; Flags: nocompression
Source: "{#Blobs}\sha256-50cbab8a892c5f2993b8c7351a99182507472def3b1374558308605d99b86b32"; DestDir: "{app}\engine"; DestName: "Qwen-LICENSE.txt"
[Icons]
Name: "{autoprograms}\Shiro"; Filename: "{app}\pythonw.exe"; Parameters: "-E -s -B ""{app}\companion.py"""; WorkingDir: "{app}"; IconFilename: "{app}\Shiro.ico"
Name: "{autodesktop}\Shiro"; Filename: "{app}\pythonw.exe"; Parameters: "-E -s -B ""{app}\companion.py"""; WorkingDir: "{app}"; IconFilename: "{app}\Shiro.ico"
[Run]
Filename: "{app}\pythonw.exe"; Parameters: "-E -s -B ""{app}\companion.py"""; WorkingDir: "{app}"; Flags: nowait skipifsilent
