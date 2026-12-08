param([switch]$InicioWindows)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

function Invoke-Docker {
    & docker.exe @args
    if ($LASTEXITCODE -ne 0) { throw "Falló al ejecutar docker $($args -join ' ')." }
}

function Get-EngineOS {
    # Docker Desktop puede aceptar conexiones al pipe antes de responder.
    $info = [Diagnostics.ProcessStartInfo]::new($dockerPath, 'version --format {{.Server.Os}}')
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $probe = [Diagnostics.Process]::Start($info)
    try {
        if (!$probe.WaitForExit(4000)) { $probe.Kill(); return }
        if ($probe.ExitCode -eq 0) { $probe.StandardOutput.ReadToEnd().Trim() }
    } finally { $probe.Dispose() }
}

function Wait-DockerDesktop {
    $engine = Get-EngineOS
    if (!$engine) {
        $desktop = Join-Path (Split-Path (Split-Path (Split-Path $dockerPath))) 'Docker Desktop.exe'
        if (!(Test-Path -LiteralPath $desktop -PathType Leaf)) {
            $desktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        }
        if (!(Test-Path -LiteralPath $desktop -PathType Leaf)) {
            throw 'No se encontró Docker Desktop. Instálalo para Windows y habilita los contenedores Linux.'
        }
        Write-Host 'Iniciando Docker Desktop. Esperando el motor Linux (hasta dos minutos)...'
        Start-Process -FilePath $desktop -WindowStyle Hidden
        $timer = [Diagnostics.Stopwatch]::StartNew()
        do {
            Start-Sleep -Seconds 2
            $engine = Get-EngineOS
        } until ($engine -or $timer.Elapsed.TotalSeconds -ge 120)
        if (!$engine) {
            throw 'Docker Desktop no respondió. Abre Docker Desktop, comprueba el estado del motor Linux y WSL 2 y vuelve a abrir AbrirPortalDocker.cmd.'
        }
    }
    if ($engine -ne 'linux') { throw 'Selecciona los contenedores Linux en Docker Desktop y vuelve a abrir el portal.' }
}

Push-Location -LiteralPath $root
try {
    $dockerPath = (Get-Command docker.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (!$dockerPath) { throw 'No se encontró docker.exe. Instala Docker Desktop con Compose para Windows y vuelve a abrir este archivo.' }
    $endpoint = Invoke-Docker context inspect --format '{{.Endpoints.docker.Host}}'
    if ($env:DOCKER_HOST -and !$env:DOCKER_CONTEXT) { $endpoint = $env:DOCKER_HOST }
    if ($endpoint -notlike 'npipe://*') { throw 'Selecciona el contexto local de Docker Desktop para abrir el portal de esta PC.' }
    Wait-DockerDesktop

    $compose = @('compose', '-f', 'compose.yaml')
    $config = Invoke-Docker @compose config --format json | Out-String | ConvertFrom-Json
    $ids = @(Invoke-Docker @compose ps --all --quiet)
    $containers = if ($ids) { Invoke-Docker inspect @ids | Out-String | ConvertFrom-Json }
    foreach ($container in $containers) {
        $owner = $container.Config.Labels.'com.docker.compose.project.working_dir'
        if (!$owner -or [IO.Path]::GetFullPath($owner) -ne $root) {
            throw "El proyecto $($config.name) tiene contenedores de otra carpeta ($owner). Revisa COMPOSE_PROJECT_NAME en .env."
        }
    }

    $volumes = @(Invoke-Docker volume ls --format '{{.Name}}')
    $found = 0
    foreach ($role in 'sql-data', 'portal-keys') {
        $name = $config.volumes.$role.name
        if ($volumes -contains $name) {
            $volume = (Invoke-Docker volume inspect $name | Out-String | ConvertFrom-Json)[0]
            if ($volume.Labels.'com.docker.compose.project' -ne $config.name -or
                $volume.Labels.'com.docker.compose.volume' -ne $role) { throw "Revisa el volumen $name. Su propietario no coincide con este proyecto." }
            $found++
        }
    }
    if (!(Test-Path -LiteralPath '.docker-local/prepared' -PathType Leaf)) {
        if ($found -or $ids -or (Get-ChildItem -LiteralPath '.docker-local' -Force -ErrorAction SilentlyContinue)) {
            throw 'Hay datos de una instalación anterior o incompleta. Revisa .env, los volúmenes y la copia original de .docker-local antes de preparar la demo.'
        }
        Write-Host "Primera instalación de $($config.name). Se construirán las imágenes y se prepararán SQL, certificados, usuarios y catálogo. Puede tardar varios minutos."
        if ($InicioWindows) { throw 'Prepara primero esta copia abriendo AbrirPortalDocker.cmd manualmente.' }
        if ((Read-Host '¿Ejecutar docker\Initialize-Demo.ps1 ahora? [S/N]') -ne 'S') { Write-Host 'Preparación cancelada.'; return }
        & "$PSScriptRoot\Initialize-Demo.ps1"
    } else {
        if ($found -ne 2) { throw 'Faltan volúmenes de datos o claves. Comprueba el nombre del proyecto en .env y recupera los volúmenes de esta copia.' }
        foreach ($file in 'ca.crt', 'portal.pfx', 'erp.pfx', 'sql.crt', 'sql.key', 'portal.json', 'erp.json', 'sql-password') {
            if (!(Test-Path -LiteralPath ".docker-local/$file" -PathType Leaf)) { throw "Falta .docker-local/$file. Recupéralo de esta instalación." }
        }
        $healthy = @($containers | Where-Object {
            $_.Config.Labels.'com.docker.compose.service' -in 'portal', 'sql', 'erp' -and
            $_.State.Running -and $_.State.Health.Status -eq 'healthy'
        } | ForEach-Object { $_.Config.Labels.'com.docker.compose.service' } | Select-Object -Unique)
        if ($healthy.Count -ne 3) {
            Write-Host 'Arrancando SQL, ERP y portal. Esperando sus comprobaciones de salud...'
            $startingServices = $true
            Invoke-Docker @compose up -d --no-build --wait --wait-timeout 180 sql erp portal
        }
    }

    $binding = Invoke-Docker @compose port portal 8443
    if ($binding -notmatch '^127\.0\.0\.1:(\d+)$') { throw "Revisa la publicación del puerto HTTPS de portal (8443): $binding" }
    $base = "https://localhost:$($Matches[1])"
    $caPath = (Resolve-Path -LiteralPath '.docker-local/ca.crt').Path
    $thumbprint = [Security.Cryptography.X509Certificates.X509Certificate2]::new($caPath).Thumbprint
    $trusted = (Test-Path "Cert:\CurrentUser\Root\$thumbprint") -or (Test-Path "Cert:\LocalMachine\Root\$thumbprint")
    if ($trusted) {
        try {
            $ready = Invoke-RestMethod -Uri "$base/health/ready" -TimeoutSec 12 -MaximumRedirection 0
            if ($ready -ne 'Healthy') { throw 'Respuesta de salud inesperada.' }
        } catch { throw "Revisa portal, el puerto publicado y el certificado HTTPS de esta copia. $($_.Exception.Message)" }
    } else {
        Write-Host 'Falta confiar en el certificado público de esta copia en Windows. Ejecuta en PowerShell:'
        Write-Host ("Import-Certificate -FilePath '" + $caPath.Replace("'", "''") + "' -CertStoreLocation Cert:\CurrentUser\Root")
        Write-Host 'Si el navegador muestra una advertencia, importa el certificado y recarga la página.'
    }
    Write-Host "Abriendo $base/Account/Login"
    Start-Process "$base/Account/Login"
    if (!$trusted) { exit 2 }
} catch {
    Write-Host "No se pudo abrir PortalPedidos. $($_.Exception.Message)" -ForegroundColor Red
    if ($config) {
        if ($startingServices) { & docker.exe @compose ps --all sql erp portal }
        Write-Host "Desde $root revisa: docker compose -f compose.yaml ps -a"
        Write-Host 'Consulta el servicio que indica el error con docker compose -f compose.yaml logs --tail 40 sql (o erp, o portal).'
    }
    exit 1
} finally { Pop-Location }
