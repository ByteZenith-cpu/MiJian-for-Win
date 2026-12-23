$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
  $cc="$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
  $v=(python -c "from version import VERSION; print(VERSION)")
  if($v -notmatch '^\d+\.\d+\.\d+$'){throw 'Invalid version'}
  "class Build { public const string Version = ""$v""; }" | Set-Content build\Version.cs -Encoding ascii
  (Get-FileHash build\out\MiJian.exe).Hash | Set-Content build\digest -Encoding ascii
  & $cc /nologo /codepage:65001 /target:winexe /platform:x64 /win32icon:logo.ico /define:UNINSTALL /out:build\Uninstall.exe Setup.cs
  if ($LASTEXITCODE) {throw 'uninstaller compile failed'}
  & $cc /nologo /codepage:65001 /target:winexe /platform:x64 /win32icon:logo.ico /resource:build\out\MiJian.exe,program /resource:build\digest,digest /resource:build\Uninstall.exe,remove /resource:NOTICE.txt,notice /resource:logo.png,logo /out:build\out\MiJian-Setup.exe Setup.cs build\Version.cs
  if ($LASTEXITCODE) {throw 'installer compile failed'}
  $test=Start-Process -FilePath (Resolve-Path 'build\out\MiJian-Setup.exe').Path -ArgumentList '--check' -WindowStyle Hidden -PassThru -Wait
  if ($test.ExitCode) {throw 'setup check failed'}
  Write-Output 'Installer payload verified'
} finally { Pop-Location }
