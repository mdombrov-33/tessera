param([string]$LocalAssets)
$ErrorActionPreference = 'Stop'
function Get-TesseraDigest([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '')
    } finally {
        $stream.Dispose()
        $sha.Dispose()
    }
}
$version = '@VERSION@'
if ($version -notmatch '^v\d+\.\d+\.\d+-alpha\.\d+$') { throw 'Use the installer from a Tessera release.' }
$architecture = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE }
if ($architecture -ne 'AMD64') {
    throw 'The standalone Windows installer currently supports x64.'
}
$base = "https://github.com/mdombrov-33/tessera/releases/download/$version"
$asset = "tessera_$($version.Substring(1))_windows_amd64_standalone.exe"
$checksums = "tessera_$($version.Substring(1))_checksums.txt"
$bin = Join-Path $env:LOCALAPPDATA 'Tessera\bin'
$target = Join-Path $bin 'tessera.exe'
$stage = Join-Path $bin ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $stage -Force | Out-Null
try {
    foreach ($file in @($checksums, $asset)) {
        $destination = Join-Path $stage $file
        if ($LocalAssets) {
            Copy-Item -LiteralPath (Join-Path $LocalAssets $file) -Destination $destination
        } else {
            Invoke-WebRequest -UseBasicParsing -Uri "$base/$file" -OutFile $destination
        }
    }
    $candidate = Join-Path $stage $asset
    $expected = @(Get-Content (Join-Path $stage $checksums) | Where-Object { $_.EndsWith("  $asset") })
    $digest = Get-TesseraDigest $candidate
    if ($expected.Count -ne 1 -or $expected[0] -ne "$digest  $asset") { throw 'Tessera checksum mismatch.' }
    if ((& $candidate --version) -ne "tessera version $($version.Substring(1))") { throw 'Unexpected Tessera version.' }
    if (Test-Path -LiteralPath $target) {
        if ((Get-Item -LiteralPath $target).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Check the existing executable path.' }
        if ((Get-TesseraDigest $target) -ne $digest) { throw 'A different Tessera executable is installed.' }
    } else {
        [IO.File]::Move($candidate, $target)
    }
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (!$LocalAssets -and ($userPath -split ';') -notcontains $bin) {
        [Environment]::SetEnvironmentVariable('Path', "$bin;$userPath", 'User')
    }
    if (($env:Path -split ';') -notcontains $bin) { $env:Path = "$bin;$env:Path" }
    if ((Get-Command tessera).Source -ne $target) { throw 'Another tessera command takes precedence. Check Get-Command tessera -All.' }
    Write-Host "Installed Tessera $version. Run tessera init in your app directory."
} finally {
    Remove-Item -LiteralPath $stage -Recurse -Force
}
