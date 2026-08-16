Param(
    [Parameter(ValueFromRemainingArguments=$true)]
    $RemainingArgs
)

# PowerShell wrapper for goal verifier
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$py = Join-Path $scriptDir 'venv\Scripts\python.exe'
$verifier = Join-Path $scriptDir 'backend\tools\goal_verifier.py'
if (Test-Path $py) {
    & $py $verifier @RemainingArgs
} else {
    & python $verifier @RemainingArgs
}
