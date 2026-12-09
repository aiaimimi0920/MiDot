[CmdletBinding()]
param(
    [string]$EnginePath,
    [string]$Destination,
    [string]$StagingRoot,
    [ValidateRange(1, 128)][int]$Jobs = 4,
    [switch]$StageOnly,
    [switch]$EditorOnly,
    [switch]$SkipBuild
)
$ErrorActionPreference = 'Stop'
$arguments = @((Join-Path $PSScriptRoot 'build-release.py'), '--jobs', [string]$Jobs)
if ($EnginePath) { $arguments += @('--engine', $EnginePath) }
if ($Destination) { $arguments += @('--destination', $Destination) }
if ($StagingRoot) { $arguments += @('--staging-root', $StagingRoot) }
if ($StageOnly) { $arguments += '--stage-only' }
if ($EditorOnly) { $arguments += '--editor-only' }
if ($SkipBuild) { $arguments += '--skip-build' }
& python @arguments
if ($LASTEXITCODE -ne 0) { throw "MiDot release build failed (exit $LASTEXITCODE). Staging and any delivery barrier are retained." }
