param([string]$GodotPath = '')

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../scripts/lib/VerificationProcess.ps1')
$fixture = Join-Path ([IO.Path]::GetTempPath()) ('midot-process-test-' + [guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $fixture)
$unrelated = $null
try {
    $shell = (Get-Command powershell.exe).Source
    $unrelated = Start-Process -FilePath $shell -ArgumentList '-NoProfile -Command Start-Sleep -Seconds 60' -PassThru -WindowStyle Hidden
    $script = Join-Path $fixture 'arguments with spaces.ps1'
    [IO.File]::WriteAllText($script, 'param([string]$Value); [Console]::WriteLine($Value); exit 7', (New-Object Text.UTF8Encoding($false)))
    $log = Join-Path $fixture 'arguments.log'
    $value = 'space and "quote" and trailing\'
    $code = Invoke-VerificationProcess -Executable $shell -Arguments @('-NoProfile', '-File', $script, '-Value', $value) -WorkingDirectory $fixture -LogPath $log
    if ($code -ne 7 -or [IO.File]::ReadAllText($log).Trim() -ne $value) {
        throw 'Verification process lost its exit code or argument boundaries.'
    }
    $streamLog = Join-Path $fixture 'streams.log'
    $code = Invoke-VerificationProcess -Executable $shell -Arguments @('-NoProfile', '-Command', '[Console]::Out.Write("DONE"); [Console]::Error.WriteLine("ERROR: probe"); exit 0') -WorkingDirectory $fixture -LogPath $streamLog
    if ($code -ne 0 -or [IO.File]::ReadAllText($streamLog) -notmatch '(?m)^ERROR: probe') {
        throw 'Combining streams hid a line-anchored error diagnostic.'
    }
    if ([IO.File]::ReadAllText($streamLog + '.stdout.log') -ne 'DONE') {
        throw 'Combining streams modified the separate stdout log.'
    }
    $actualEngine = Join-Path $fixture 'engine.exe'
    [IO.File]::WriteAllText($actualEngine, 'engine fixture', (New-Object Text.UTF8Encoding($false)))
    foreach ($suffix in @('.console.exe', '_console.exe', ' console.exe', 'console.exe')) {
        $launcher = Join-Path $fixture ('engine' + $suffix)
        [IO.File]::WriteAllText($launcher, 'wrapper fixture', (New-Object Text.UTF8Encoding($false)))
        $resolvedEngine = Resolve-VerificationExecutable -Executable $launcher
        if ($resolvedEngine -ne $actualEngine) { throw "Unresolved Godot launcher: $launcher" }
        $copiedEngine = Join-Path $fixture 'godot.dynamic-theme-template.exe'
        Copy-Item -LiteralPath $resolvedEngine -Destination $copiedEngine -Force
        if ([IO.File]::ReadAllText($copiedEngine) -ne 'engine fixture') {
            throw 'Template staging copied the console wrapper instead of the engine.'
        }
    }
    Write-Output 'PASS diagnostics and template staging: stream boundaries and console naming conventions'
    $timedOut = $false
    try {
        Invoke-VerificationProcess -Executable $shell -Arguments @('-NoProfile', '-Command', 'Start-Sleep -Seconds 60') -WorkingDirectory $fixture -LogPath (Join-Path $fixture 'timeout.log') -TimeoutSeconds 1 | Out-Null
    } catch {
        if ($_.Exception.Message -notlike 'Verification timed out*') { throw }
        $timedOut = $true
    }
    if (-not $timedOut -or $unrelated.HasExited) {
        throw 'Timeout cleanup did not preserve the unrelated process.'
    }
    if ($GodotPath) {
        $godot = (Resolve-Path -LiteralPath $GodotPath).Path
        $probe = Join-Path $fixture 'timeout.gd'
        [IO.File]::WriteAllText($probe, "extends SceneTree`nfunc _initialize():`n`tOS.delay_msec(60000)`n", (New-Object Text.UTF8Encoding($false)))
        $timedOut = $false
        try {
            Invoke-VerificationProcess -Executable $godot -Arguments @('--headless', '--path', $fixture, '--script', $probe) -WorkingDirectory $fixture -LogPath (Join-Path $fixture 'godot-timeout.log') -TimeoutSeconds 2 | Out-Null
        } catch {
            if ($_.Exception.Message -notlike 'Verification timed out*') { throw }
            $timedOut = $true
        }
        $remaining = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -like 'godot*' -and ([string]$_.CommandLine).Contains($probe)
        })
        if (-not $timedOut -or $remaining.Count -ne 0 -or $unrelated.HasExited) {
            throw 'Godot console-launcher timeout left a child or affected an unrelated process.'
        }
        Write-Output 'PASS Godot console path: direct engine timeout leaves no orphan'
    }
    Write-Output 'PASS verification process: quoting, exit status, timeout, unrelated process preservation'
}
finally {
    if ($unrelated) {
        if (-not $unrelated.HasExited) { $unrelated.Kill(); $unrelated.WaitForExit() }
        $unrelated.Dispose()
    }
    $resolved = [IO.Path]::GetFullPath($fixture)
    $prefix = Join-Path ([IO.Path]::GetTempPath()) 'midot-process-test-'
    if ($resolved.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
