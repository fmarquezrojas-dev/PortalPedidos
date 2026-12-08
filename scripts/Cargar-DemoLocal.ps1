param([switch]$SoloAtencion)

$ErrorActionPreference = 'Stop'
$project = Join-Path (Split-Path $PSScriptRoot -Parent) 'src\Portal.Web'
$credentialDir = Join-Path $env:LOCALAPPDATA 'PortalPedidos\DemoWindows'
function Read-DemoPassword([string]$name) {
    $path = Join-Path $credentialDir "$name.xml"
    if (!(Test-Path -LiteralPath $path)) {
        $bytes = New-Object byte[] 32
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
        $secret = ConvertTo-SecureString ('Aa1!' + [Convert]::ToBase64String($bytes)) -AsPlainText -Force
        $credential = [Management.Automation.PSCredential]::new($name, $secret)
        try { $credential | Export-Clixml -LiteralPath $path -NoClobber }
        catch { if (!(Test-Path -LiteralPath $path)) { throw } }
    }
    return (Import-Clixml -LiteralPath $path).GetNetworkCredential().Password
}

$previousEnvironment = $env:ASPNETCORE_ENVIRONMENT
$previousDotnet = $env:DOTNET_ENVIRONMENT
$previousPassword = $env:WindowsDemo__Password
$previousRecovery = $env:WindowsDemo__RecoveryPassword
$previousAdmin = $env:WindowsDemo__AdminPassword
try {
    $env:ASPNETCORE_ENVIRONMENT = $env:DOTNET_ENVIRONMENT = 'Development'
    $command = '--windows-attention'
    if (!$SoloAtencion) {
        New-Item -Path $credentialDir -ItemType Directory -Force | Out-Null
        $env:WindowsDemo__Password = Read-DemoPassword 'comercial'
        $env:WindowsDemo__RecoveryPassword = Read-DemoPassword 'recuperacion'
        $env:WindowsDemo__AdminPassword = Read-DemoPassword 'ti'
        $command = '--windows-demo'
    }
    dotnet run --project $project --configuration Release --no-launch-profile -- $command
    if ($LASTEXITCODE -ne 0) { throw "La carga local termino con codigo $LASTEXITCODE." }
} finally {
    $env:ASPNETCORE_ENVIRONMENT = $previousEnvironment
    $env:DOTNET_ENVIRONMENT = $previousDotnet
    $env:WindowsDemo__Password = $previousPassword
    $env:WindowsDemo__RecoveryPassword = $previousRecovery
    $env:WindowsDemo__AdminPassword = $previousAdmin
}
