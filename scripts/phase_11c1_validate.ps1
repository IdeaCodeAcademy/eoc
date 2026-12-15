# Extract this trusted kit on the target host first. No policy or global PATH changes.
param(
    [Parameter(Mandatory = $true)][string]$OutputFile,
    [switch]$ConfirmNative
)
$ErrorActionPreference = 'Stop'
$driver = Join-Path $PSScriptRoot 'phase_11c1_platform_kit.py'
if (-not (Test-Path -LiteralPath $driver -PathType Leaf)) { throw 'Missing platform driver.' }
$invokeArgs = @('-I', '-B', '-X', 'utf8', $driver, 'run', '--output', $OutputFile)
if ($ConfirmNative) { $invokeArgs += '--confirm-native' }
if ($env:EOC_PYTHON) {
    $python = (Get-Command -Name $env:EOC_PYTHON -CommandType Application -ErrorAction Stop).Source
    & $python @invokeArgs
} elseif (Get-Command -Name py.exe -CommandType Application -ErrorAction SilentlyContinue) {
    & py.exe -3 @invokeArgs
} else {
    & python.exe @invokeArgs
}
exit $LASTEXITCODE
