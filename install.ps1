# Launch a reviewed local EOC bundle without modifying execution policy or global settings.
$ErrorActionPreference = "Stop"
$bootstrap = Join-Path $PSScriptRoot "bootstrap.py"
if (!(Test-Path -LiteralPath $bootstrap -PathType Leaf)) {
    $bootstrap = Join-Path $PSScriptRoot "eoc/installer.py"
}
if (!(Test-Path -LiteralPath $bootstrap -PathType Leaf)) {
    throw "Missing the reviewed EOC installer."
}
if ($env:EOC_PYTHON) {
    $python = (Get-Command -Name $env:EOC_PYTHON -CommandType Application -ErrorAction Stop).Source
    & $python -I -B -X utf8 $bootstrap @args
} elseif (Get-Command -Name py.exe -CommandType Application -ErrorAction SilentlyContinue) {
    & py.exe -3 -I -B -X utf8 $bootstrap @args
} else {
    & python.exe -I -B -X utf8 $bootstrap @args
}
exit $LASTEXITCODE
