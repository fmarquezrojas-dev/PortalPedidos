param(
    [Parameter(Mandatory)]
    [ValidateSet('Activar', 'Desactivar', 'Estado')]
    [string]$Accion
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$target = (Get-Item -LiteralPath (Join-Path $root 'AbrirPortalDocker.cmd')).FullName
$path = Join-Path ([Environment]::GetFolderPath('Startup')) 'Abrir PortalPedidos.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($path)
if ((Test-Path -LiteralPath $path) -and $shortcut.TargetPath -ne $target) {
    throw "El acceso existente apunta a otra instalación. Revisa $path."
}
if ($Accion -eq 'Activar') {
    $shortcut.TargetPath = $target
    $shortcut.Arguments = '/inicio'
    $shortcut.WorkingDirectory = $root
    $shortcut.Description = 'Abre la instalación diaria de PortalPedidos en Docker'
    $shortcut.WindowStyle = 7
    $shortcut.Save()
} elseif ($Accion -eq 'Desactivar' -and (Test-Path -LiteralPath $path)) {
    Remove-Item -LiteralPath $path
}
$approval = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder'
$name = Split-Path $path -Leaf
$flag = (Get-ItemProperty -LiteralPath $approval -ErrorAction SilentlyContinue).$name
if ($Accion -eq 'Activar' -and $flag -and $flag[0] -eq 3) {
    Remove-ItemProperty -LiteralPath $approval -Name $name
    $flag = $null
}
if ((Test-Path -LiteralPath $path) -and (!$flag -or $flag[0] -ne 3)) {
    Write-Output "Activado para este usuario: $path"
} else {
    Write-Output 'Inicio automático desactivado.'
}
