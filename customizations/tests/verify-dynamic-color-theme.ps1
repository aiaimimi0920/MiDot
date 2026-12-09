[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$GodotPath,
    [ValidateSet('Runtime', 'Editor', 'Benchmark', 'Cpp', 'Template')][string]$Mode = 'Runtime',
    [string]$EditorPath = '',
    [string]$EnginePath = '',
    [string]$OutputPath = '',
    [ValidateRange(10, 1800)][int]$TimeoutSeconds = 240
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../scripts/lib/VerificationProcess.ps1')
if (-not $EnginePath) {
    $EnginePath = Join-Path $PSScriptRoot '../../engine'
}
$project = (Resolve-Path (Join-Path $PSScriptRoot 'dynamic_color_theme')).Path
$godot = Resolve-VerificationExecutable -Executable (Resolve-Path -LiteralPath $GodotPath).Path
if (-not $OutputPath) {
    $OutputPath = Join-Path $project 'output'
}
[void](New-Item -ItemType Directory -Force -Path $OutputPath)
$output = (Resolve-Path -LiteralPath $OutputPath).Path
if ($Mode -eq 'Template') {
    if (-not $EditorPath) {
        throw 'Template verification requires -EditorPath to export its PCK.'
    }
    $editor = (Resolve-Path -LiteralPath $EditorPath).Path
    $sourceGodot = $godot
    $godot = Join-Path $output 'godot.dynamic-theme-template.exe'
    Copy-Item -LiteralPath $sourceGodot -Destination $godot -Force
    $spout = Join-Path (Split-Path -Parent $sourceGodot) 'SpoutLibrary.dll'
    if (Test-Path -LiteralPath $spout) {
        Copy-Item -LiteralPath $spout -Destination $output -Force
    }
    $pack = [IO.Path]::ChangeExtension($godot, '.pck')
}
$stdout = Join-Path $output ($Mode.ToLowerInvariant() + '.log')
$stderr = $stdout + '.stderr.log'
$arguments = @('--path', $project)
switch ($Mode) {
    'Runtime' { $arguments += @('--position', '12000,12000', '--rendering-method', 'gl_compatibility', '--script', 'runtime_smoke.gd') }
    'Editor' { $arguments += @('--editor', '--language', 'en', '--rendering-method', 'gl_compatibility', '--', '--theme-editor-smoke') }
    'Benchmark' { $arguments += @('--headless', '--script', 'benchmark.gd') }
    'Cpp' { $arguments += @('--headless', '--test', '--test-case=*[ColorScheme]*,*[Theme]*,*Dynamic theme*,*Static built-in*,*StyleBox*') }
    'Template' { $arguments = @('--position', '12000,12000', '--rendering-method', 'gl_compatibility') }
}

$workingDirectory = (Resolve-Path -LiteralPath $EnginePath).Path
$exitCode = 1
try {
    if ($Mode -eq 'Template') {
        $exportOut = Join-Path $output 'export.log'
        $exportErr = $exportOut + '.stderr.log'
        $exportArguments = @('--headless', '--path', $project, '--export-pack', 'TemplateSmoke', $pack)
        $exportCode = Invoke-VerificationProcess -Executable $editor -Arguments $exportArguments -WorkingDirectory $workingDirectory -LogPath $exportOut -TimeoutSeconds $TimeoutSeconds
        $exportLog = [IO.File]::ReadAllText($exportOut)
        if ($exportCode -ne 0 -or $exportLog -match 'SCRIPT ERROR:|(?m)^ERROR:' -or -not (Test-Path -LiteralPath $pack)) {
            throw "Template PCK export failed (exit $exportCode). See $exportOut and $exportErr."
        }
    }
    $exitCode = Invoke-VerificationProcess -Executable $godot -Arguments $arguments -WorkingDirectory $workingDirectory -LogPath $stdout -TimeoutSeconds $TimeoutSeconds
    $log = [IO.File]::ReadAllText($stdout)
    if ($exitCode -ne 0 -or $log -match 'SCRIPT ERROR:|(?m)^ERROR:') {
        throw "Dynamic theme $Mode verification failed (exit $exitCode). See $stdout and $stderr."
    }
    $marker = switch ($Mode) {
        'Runtime' { 'DYNAMIC_THEME_RUNTIME' }
        'Editor' { 'DYNAMIC_THEME_EDITOR' }
        'Benchmark' { 'BENCH_TEXTURE' }
        'Cpp' { '\[doctest\] Status: SUCCESS!' }
        'Template' { 'DYNAMIC_THEME_RUNTIME' }
    }
    if ($log -notmatch $marker -or $log -match 'test cases:\s+0\s+\|') {
        throw "Dynamic theme $Mode verification produced no completion evidence. See $stdout and $stderr."
    }
    Write-Output "$Mode passed. Evidence: $stdout"
}
catch { throw }
