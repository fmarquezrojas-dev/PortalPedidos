$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$services = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()

function Start-LocalService([string]$project) {
    $directory = Join-Path $root "src\$project"
    $settings = Get-Content -LiteralPath (Join-Path $directory 'Properties\launchSettings.json') -Raw | ConvertFrom-Json
    $profile = $settings.profiles.https
    $start = [System.Diagnostics.ProcessStartInfo]::new()
    $start.FileName = Join-Path $directory "bin\Debug\net10.0\$project.exe"
    $start.WorkingDirectory = $directory
    $start.UseShellExecute = $false
    $start.RedirectStandardInput = $true
    foreach ($variable in $profile.environmentVariables.psobject.Properties) {
        $start.EnvironmentVariables[$variable.Name] = $variable.Value
    }
    $start.EnvironmentVariables['ASPNETCORE_URLS'] = $profile.applicationUrl
    $start.EnvironmentVariables['DOTNET_LAUNCH_PROFILE'] = 'https'
    $start.EnvironmentVariables['PORTAL_LOCAL_LAUNCHER'] = '1'
    $services.Add([System.Diagnostics.Process]::Start($start))
}

function Assert-ServicesRunning {
    foreach ($service in $services) {
        if ($service.HasExited) {
            throw "El servicio con PID $($service.Id) termino con codigo $($service.ExitCode)."
        }
    }
}

try {
    Start-LocalService 'ErpSimulator.Api'
    Start-LocalService 'Portal.Web'
    Write-Host '[3/3] Esperando la respuesta del ERP y del portal...'
    $deadline = [DateTime]::UtcNow.AddSeconds(120)
    do {
        Assert-ServicesRunning
        try {
            $erp = Invoke-RestMethod 'https://localhost:7117/health' -TimeoutSec 2
            $web = Invoke-RestMethod 'https://localhost:7271/health' -TimeoutSec 2
            if ($erp.service -eq 'ErpSimulator.Api' -and $web.service -eq 'Portal.Web') { break }
        } catch [System.Net.WebException] { }
        if ([DateTime]::UtcNow -ge $deadline) { throw 'Los servicios no respondieron a tiempo.' }
        Start-Sleep -Milliseconds 500
    } while ($true)

    Start-Process 'https://localhost:7271/Account/Login'
    Write-Host 'Pulsa Entrar en esta consola o cierra la ventana para detener ambos servicios.'
    $inputStream = [Console]::OpenStandardInput()
    $end = $inputStream.ReadAsync([byte[]]::new(1), 0, 1)
    while (-not $end.Wait(500)) { Assert-ServicesRunning }
} finally {
    # Cada proceso recibe EOF en su propia entrada, incluso si el iniciador desaparece.
    foreach ($service in $services) { $service.StandardInput.Close() }
    foreach ($service in $services) { $service.WaitForExit(); $service.Dispose() }
}
