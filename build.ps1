$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 python checks.py
 if ($LASTEXITCODE) {throw 'checks failed'}
 python -m PyInstaller --noconfirm --clean --onefile --windowed --distpath build/out --workpath build/tmp --specpath . --name MiJian --icon logo.ico --add-data 'logo.ico;.' --add-data 'logo.png;.' --collect-all winrt --collect-data pypinyin --hidden-import PIL._tkinter_finder --exclude-module PIL.ImageQt --exclude-module numpy --exclude-module matplotlib --exclude-module scipy --exclude-module IPython --exclude-module pytest --exclude-module cryptography --add-data "NOTICE.txt;." --exclude-module setuptools app.py
 if ($LASTEXITCODE) {throw 'PyInstaller failed'}
} finally {Pop-Location}
