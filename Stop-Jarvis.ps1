$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $repo '.env'

foreach ($line in Get-Content -LiteralPath $envFile) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith('#') -or $trimmed -notmatch '=') { continue }
    $name, $value = $trimmed -split '=', 2
    $value = $value.Trim().Trim('"').Trim("'")
    if ($name.Trim() -match '^[A-Za-z_][A-Za-z0-9_]*$') {
        [Environment]::SetEnvironmentVariable($name.Trim(), $value, 'Process')
    }
}

$personalConfig = Join-Path $repo 'configs\openjarvis\gusta-jarvis.toml'
$defaultConfig = Join-Path $repo 'configs\openjarvis\jarvis.toml'
$env:OPENJARVIS_CONFIG = if (Test-Path -LiteralPath $personalConfig) { $personalConfig } else { $defaultConfig }
$env:OPENJARVIS_HOME = Join-Path $env:LOCALAPPDATA 'OpenJarvis'
$uvScripts = (& py -3.14 -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))" 2>$null).Trim()
$uv = Get-Command uv -ErrorAction SilentlyContinue
$uvPath = if ($uv) { $uv.Source } else { $null }
if (-not $uvPath -and $uvScripts) {
    $uvExe = Join-Path $uvScripts 'uv.exe'
    if (Test-Path -LiteralPath $uvExe) { $uvPath = $uvExe }
}
if (-not $uvPath) { throw 'Não encontrei o uv.' }

Push-Location $repo
try {
    & $uvPath run --no-sync --extra desktop --extra voice --extra voice-windows --extra wakeword-windows jarvis stop
    Get-CimInstance Win32_Process |
        Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*openjarvis.cli.wake_listener*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-Process -Name 'openjarvis-desktop' -ErrorAction SilentlyContinue | Stop-Process -Force
}
finally {
    Pop-Location
}
