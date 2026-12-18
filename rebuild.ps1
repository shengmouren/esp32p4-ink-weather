$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$idf=$env:IDF_PATH
if (!$idf) {throw 'Start this script in an ESP-IDF 6.1.1 PowerShell environment.'}
$env:IDF_COMPONENT_MANAGER='0'
$env:PYTHONUTF8='1'
$env:IDF_TARGET='esp32p4'
$env:TEMP=$env:TMP=Join-Path $PSScriptRoot 'tmp'
$env:PYTHONDONTWRITEBYTECODE=1
$env:IDF_CCACHE_ENABLE='0'
$null=New-Item -ItemType Directory -Force -Path $env:TEMP
python "$idf\tools\idf.py" reconfigure
if ($LASTEXITCODE -ne 0) {throw 'IDF configure failed'}
ninja -j 10 -C build esp-idf/esp_system/ld/sections.ld
if ($LASTEXITCODE -ne 0) {throw 'Section generation failed'}
python .\ram_layout.py
if ($LASTEXITCODE -ne 0) {throw 'Unsupported linker script'}
ninja -j 10 -C build
if ($LASTEXITCODE -ne 0) {throw 'Build failed'}
python -m esptool --chip esp32p4 image-info .\build\p4_ink.bin
if ($LASTEXITCODE -ne 0) {throw 'Image validation failed'}
Copy-Item -LiteralPath .\build\p4_ink.bin -Destination .\epd.ram.bin -Force
[IO.File]::WriteAllText("$PSScriptRoot\epd.sha256",(Get-FileHash .\epd.ram.bin).Hash.ToLowerInvariant())
Write-Output 'E6 test image prepared. No hardware accessed.'
