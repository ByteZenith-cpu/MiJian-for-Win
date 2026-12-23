param([Parameter(Mandatory=$true)][string]$Notes)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 if (!(Test-Path -LiteralPath $env:MJ_SIGNING_KEY)) {throw 'Set MJ_SIGNING_KEY first'}
 $channel=Join-Path $PSScriptRoot ('build/channel-'+[guid]::NewGuid().ToString('N'))
 $url=git remote get-url origin
 if($url -ne 'https://github.com/zhaomengliu666-debug/MiJian-for-Win.git'){throw 'Unexpected origin'}
 git clone --single-branch --branch windows-beta --depth 1 $url $channel
 if($LASTEXITCODE){throw 'Could not fetch channel'}
 $previous=(Get-Content (Join-Path $channel version.json) -Raw -Encoding UTF8 | ConvertFrom-Json).version
 $v=python -c "from version import VERSION; print(VERSION)"
 if([version]$v -le [version]$previous){throw 'Increase VERSION before publishing'}
 foreach($name in 'MiJian.exe','MiJian-Setup.exe'){
   Copy-Item -LiteralPath (Join-Path 'build/out' $name) -Destination (Join-Path $channel $name)
 }
 python release.py $channel $Notes
 if($LASTEXITCODE){throw 'Signing failed'}
 git -C $channel add -- MiJian.exe MiJian-Setup.exe version.json version.sig
 if($LASTEXITCODE){throw 'Staging failed'}
 git -C $channel -c user.name=zhaomengliu666-debug -c user.email=zhaomengliu666-debug@users.noreply.github.com commit -m "Windows beta $v"
 if($LASTEXITCODE){throw 'No commit'}
 git -C $channel push origin windows-beta
 if($LASTEXITCODE){throw 'Channel unchanged. Check permissions and retry.'}
} finally {Pop-Location}
