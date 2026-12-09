[CmdletBinding()]
param(
    [ValidateRange(1, 8)][int]$Jobs = 2,
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$catalog = Join-Path $repository 'customizations'
$lock = Get-Content -Raw -Encoding UTF8 (Join-Path $catalog 'stack.lock.json') | ConvertFrom-Json
$base = 'C:\Users\Public\BuildStaging\MiDotLinuxLaptop'
$source = Join-Path $base ($lock.integration.commit + '\source')
$engine = Join-Path $source 'engine'
$distribution = 'MiDotBuild'
$archive = Join-Path $base 'ubuntu-jammy-wsl-amd64-ubuntu22.04lts.rootfs.tar.gz'
$serviceConfig = Join-Path $HOME 'ReleaseDistribution\config.json'
$config = Get-Content -Raw -Encoding UTF8 $serviceConfig | ConvertFrom-Json
if ($config.device -ne 'windows-laptop' -or $config.platform -ne 'windows-x64') {
    throw 'This entry must run on the Windows laptop publisher.'
}
$publishRoot = [string]$config.publish_roots.'linux-x64'
if ($publishRoot -ne 'C:/Users/Public/Project/Release/.publish/linux-x64') {
    throw 'The laptop Linux publish root has not been configured.'
}
New-Item -ItemType Directory -Force $source | Out-Null
$mutex = [IO.File]::Open((Join-Path $base 'build.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
$previousWslUtf8 = $env:WSL_UTF8
$previousEncoding = [Console]::OutputEncoding
try {
    $env:WSL_UTF8 = '1'
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    if (-not (Test-Path -LiteralPath $engine)) {
        # Seed official Git objects from the laptop's existing checkout, then
        # restore the official upstream URL. The initializer restores the bundle.
        $seed = ([Uri]([IO.Path]::GetFullPath((Join-Path $repository 'engine')))).AbsoluteUri
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'initialize-engine.ps1') -EnginePath $engine -UpstreamUrl $seed
        if ($LASTEXITCODE -ne 0) { throw 'Independent engine initialization failed; evidence retained.' }
        & git -C $engine remote set-url origin https://github.com/godotengine/godot.git
        if ($LASTEXITCODE -ne 0) { throw 'Cannot restore official engine origin.' }
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'initialize-engine.ps1') -EnginePath $engine
    if ($LASTEXITCODE -ne 0) { throw 'Existing build checkout does not match the current catalog.' }
    Copy-Item -LiteralPath $catalog -Destination $source -Recurse -Force
    if ($PrepareOnly) {
        Write-Output "Prepared laptop build source: $source"
        return
    }
    $distributions = (& wsl.exe --list --quiet | Out-String).Replace([string][char]0, '')
    if ($LASTEXITCODE -ne 0) { throw 'WSL is not ready. Complete the required Windows restart first.' }
    if (($distributions -split '\r?\n' | ForEach-Object { $_.Trim() }) -notcontains $distribution) {
        $sumLine = Get-Content (Join-Path $base 'SHA256SUMS') | Where-Object { $_ -match 'ubuntu-jammy-wsl-amd64-ubuntu22.04lts.rootfs.tar.gz$' }
        if (@($sumLine).Count -ne 1 -or (Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne ($sumLine -split '\s+')[0]) {
            throw 'Ubuntu archive does not match the official SHA256SUMS.'
        }
        & wsl.exe --import $distribution (Join-Path $base 'WSL') $archive --version 2
        if ($LASTEXITCODE -ne 0) { throw 'WSL import failed; do not remove the installation or reboot automatically.' }
    }
    $linuxSource = '/mnt/c/' + $source.Substring(3).Replace('\', '/')
    $linuxDestination = '/mnt/c/Users/Public/Project/Release/.publish/linux-x64/MiDot'
    & wsl.exe -d $distribution -u root -- bash "$linuxSource/customizations/scripts/build-linux-laptop.sh" $linuxSource $linuxDestination ([string]$Jobs)
    if ($LASTEXITCODE -ne 0) { throw 'Laptop Linux build failed; staging and logs are retained.' }
}
finally {
    $env:WSL_UTF8 = $previousWslUtf8
    [Console]::OutputEncoding = $previousEncoding
    $mutex.Dispose()
}
