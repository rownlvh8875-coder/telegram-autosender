# First run from a source checkout. The portable distribution already includes these files.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $root 'runtime'
if (Test-Path -LiteralPath $runtime) {throw 'A runtime folder already exists. Use a fresh checkout.'}
if (-not [Environment]::Is64BitOperatingSystem) {throw 'Windows x64 is required.'}
$temp = Join-Path ([IO.Path]::GetTempPath()) ('onebyone-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $temp | Out-Null
try {
    $archive = Join-Path $temp 'python.zip'
    $stage = Join-Path $temp 'runtime'
    $url = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'
    $expected = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $archive
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
        throw 'The Python download did not match its expected SHA-256.'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $stage
    & (Join-Path $stage 'python.exe') -I -B -X utf8 (Join-Path $PSScriptRoot 'runtime.py') --runtime $stage
    if ($LASTEXITCODE -ne 0) {throw 'Could not prepare app dependencies.'}
    Move-Item -LiteralPath $stage -Destination $runtime
} finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}
