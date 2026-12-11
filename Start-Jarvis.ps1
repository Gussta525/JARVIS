$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$envFile = Join-Path $repo '.env'

if (-not (Test-Path -LiteralPath $envFile)) {
    throw 'Arquivo .env não encontrado. Copie o modelo local e configure NIM_API_KEY.'
}

foreach ($line in Get-Content -LiteralPath $envFile) {
    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith('#') -or $trimmed -notmatch '=') { continue }
    $name, $value = $trimmed -split '=', 2
    $value = $value.Trim().Trim('"').Trim("'")
    if ($name.Trim() -match '^[A-Za-z_][A-Za-z0-9_]*$') {
        [Environment]::SetEnvironmentVariable($name.Trim(), $value, 'Process')
    }
}

if (-not $env:NIM_API_KEY) {
    throw 'Configure uma chave NVIDIA nova em NIM_API_KEY no arquivo .env. Não reutilize a chave antiga exposta.'
}

$personalConfig = Join-Path $repo 'configs\openjarvis\gusta-jarvis.toml'
$defaultConfig = Join-Path $repo 'configs\openjarvis\jarvis.toml'
$env:OPENJARVIS_CONFIG = if (Test-Path -LiteralPath $personalConfig) { $personalConfig } else { $defaultConfig }
$env:OPENJARVIS_HOME = Join-Path $env:LOCALAPPDATA 'OpenJarvis'
$env:OPENJARVIS_ROOT = $repo
$env:OPENJARVIS_DESKTOP_EXE = Join-Path $env:LOCALAPPDATA 'OpenJarvis\openjarvis-desktop.exe'

Push-Location $repo
try {
    $uv = Get-Command uv -ErrorAction SilentlyContinue
    $uvPath = if ($uv) { $uv.Source } else { $null }
    if (-not $uvPath) {
        # uv may be installed for the current Python user but absent from PATH.
        $uvScripts = (& py -3.14 -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))" 2>$null).Trim()
        $uvExe = if ($uvScripts) { Join-Path $uvScripts 'uv.exe' } else { $null }
        if ($uvExe -and (Test-Path -LiteralPath $uvExe)) {
            $env:PATH = "$uvScripts;$env:PATH"
            $uvPath = $uvExe
        }
    }

    if (-not $uvPath) {
        throw 'Não encontrei o uv. Instale com: py -3.14 -m pip install --user uv'
    }

    & $uvPath sync --extra desktop --extra voice --extra voice-windows --extra wakeword-windows
    if ($LASTEXITCODE -ne 0) { throw 'Não consegui preparar as dependências do Jarvis.' }

    if (-not (Test-Path -LiteralPath $env:OPENJARVIS_DESKTOP_EXE)) {
        throw 'O aplicativo OpenJarvis Desktop não está instalado.'
    }

    $inferenceDir = Join-Path $env:USERPROFILE '.openjarvis'
    $inferencePath = Join-Path $inferenceDir 'inference.json'
    if (-not (Test-Path -LiteralPath $inferencePath)) {
        New-Item -ItemType Directory -Force -Path $inferenceDir | Out-Null
        $inference = @{
            kind = 'custom'
            confirmed = $true
            model = 'nvidia/nemotron-3.5-super-vl-120b-a12b'
            host = 'https://integrate.api.nvidia.com'
            engine = 'nim'
        } | ConvertTo-Json
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($inferencePath, $inference, $utf8NoBom)
    }

    & $uvPath run --no-sync --extra desktop --extra voice --extra voice-windows --extra wakeword-windows jarvis start --port 8000
    if ($LASTEXITCODE -ne 0) { throw 'Não consegui iniciar o servidor local do Jarvis.' }

    $logDir = Join-Path $env:LOCALAPPDATA 'OpenJarvis'
    New-Item -ItemType Directory -Force -Path $logDir | Out-Null
    Start-Process -FilePath $uvPath `
        -ArgumentList @('run', '--no-sync', '--extra', 'voice-windows', '--extra', 'wakeword-windows', 'python', '-m', 'openjarvis.cli.wake_listener') `
        -WorkingDirectory $repo -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'wake-listener.out.log') `
        -RedirectStandardError (Join-Path $logDir 'wake-listener.err.log') | Out-Null

}
finally {
    Pop-Location
}
