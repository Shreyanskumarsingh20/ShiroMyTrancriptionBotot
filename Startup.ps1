param([switch]$Remove)
$ErrorActionPreference = "Stop"
$shortcut = Join-Path ([Environment]::GetFolderPath("Startup")) "TalkBot Dictation.lnk"
if ($Remove) {
    if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut }
    return
}
$launcher = (Resolve-Path "$PSScriptRoot\.venv\Scripts\pythonw.exe").Path
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
$link.TargetPath = $launcher
$link.WorkingDirectory = $PSScriptRoot
$link.Arguments = '"' + "$PSScriptRoot\companion.py" + '"'
$link.Save()
