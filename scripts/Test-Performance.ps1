[CmdletBinding()]
param(
    [ValidateSet('Prepare','Test','Clean')][string]$Action = 'Test',
    [ValidateSet('Smoke','Baseline','Load','Stress','Spike','Soak')][string]$Profile = 'Smoke',
    [ValidateSet('All','Dashboard','Customers','Search','Inventory','Orders','Create','Edit',
        'Submit','Outbox','Integration','Attention','Audit')][string]$Scenario = 'All',
    [ValidateRange(1,100)][int]$Users,
    [ValidateRange(15,3600)][int]$Seconds,
    [ValidateSet('Small','Medium','Large')][string]$Data = 'Small',
    [ValidateRange(1,999999)][int]$Seed = 2027,
    [ValidateRange(1,1000)][int]$Batch,
    [ValidatePattern('^[a-f0-9]{16}$')][string]$RunId,
    [ValidateRange(1,5)][int]$Repeat = 1,
    [switch]$Outage,
    [switch]$Keep,
    [switch]$FunctionalOnly,
    [string]$Export,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$runner = Join-Path (Split-Path $PSScriptRoot -Parent) 'performance/run.py'
$parameters = @('-B', $runner, '--action', $Action.ToLowerInvariant(),
    '--profile', $Profile.ToLowerInvariant(), '--scenario', $Scenario.ToLowerInvariant(),
    '--size', $Data.ToLowerInvariant(), '--seed', $Seed, '--repeat', $Repeat)
if ($RunId) { $parameters += @('--id', $RunId) }
if ($Users) { $parameters += @('--users', $Users) }
if ($Seconds) { $parameters += @('--seconds', $Seconds) }
if ($Batch) { $parameters += @('--batch', $Batch) }
if ($Keep) { $parameters += '--keep' }
if ($FunctionalOnly) { $parameters += '--functional-only' }
if ($Outage) { $parameters += '--outage' }
if ($Export) { $parameters += @('--export', $Export) }
& $Python @parameters
if ($LASTEXITCODE -ne 0) { throw "Performance exit code $LASTEXITCODE. Check artifacts/portalpedidos-perf-*." }
