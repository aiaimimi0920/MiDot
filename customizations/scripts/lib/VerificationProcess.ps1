# Resolve the console naming conventions supported by Godot's Windows wrapper.
# Call this before copying/renaming a binary as well as before launching it.
function Resolve-VerificationExecutable {
    param([Parameter(Mandatory = $true)][string]$Executable)
    if ($Executable -match '(?:[._ ]?console)\.exe$') {
        $engineExecutable = $Executable -replace '(?:[._ ]?console)\.exe$', '.exe'
        if (-not (Test-Path -LiteralPath $engineExecutable -PathType Leaf)) {
            throw "Godot console launcher has no sibling engine: $engineExecutable"
        }
        return $engineExecutable
    }
    return $Executable
}

# Run one owned process. Never discover cleanup targets by executable name.
function Invoke-VerificationProcess {
    param(
        [Parameter(Mandatory = $true)][string]$Executable,
        [string[]]$Arguments = @(),
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$LogPath,
        [int]$TimeoutSeconds = 240
    )
    # Godot's console executable is a launcher, not the engine process. Redirect
    # the sibling engine directly so the owned handle also owns its lifetime.
    $Executable = Resolve-VerificationExecutable -Executable $Executable
    $quoted = @($Arguments | ForEach-Object {
        '"' + ([regex]::Replace(([regex]::Replace($_, '(\\*)"', '$1$1\"')), '(\\+)$', '$1$1')) + '"'
    })
    $outPath = $LogPath + '.stdout.log'
    $errPath = $LogPath + '.stderr.log'
    $owned = $null
    try {
        $owned = Start-Process -FilePath $Executable -ArgumentList $quoted -WorkingDirectory $WorkingDirectory -PassThru -WindowStyle Hidden -RedirectStandardOutput $outPath -RedirectStandardError $errPath
        $null = $owned.Handle
        if (-not $owned.WaitForExit($TimeoutSeconds * 1000)) {
            throw "Verification timed out after $TimeoutSeconds seconds: $Executable"
        }
        $owned.WaitForExit()
        return $owned.ExitCode
    }
    finally {
        if ($owned) {
            if (-not $owned.HasExited) {
                $owned.Kill()
                $owned.WaitForExit()
            }
            $owned.Dispose()
        }
        $content = ''
        foreach ($path in @($outPath, $errPath)) {
            if (Test-Path -LiteralPath $path) {
                $part = [IO.File]::ReadAllText($path)
                if ($part.Length -gt 0) {
                    # Keep line-anchored diagnostics visible even when stdout
                    # ends without a newline. Separate logs remain byte exact.
                    if ($content.Length -gt 0 -and -not $content.EndsWith("`n")) {
                        $content += "`n"
                    }
                    $content += $part
                }
            }
        }
        [IO.File]::WriteAllText($LogPath, $content, (New-Object Text.UTF8Encoding($false)))
    }
}
