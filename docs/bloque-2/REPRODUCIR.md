# Repetir las validaciones del bloque 2

Desde PowerShell en la raíz del repositorio, el control más corto lee los JSON guardados y comprueba sus invariantes. No inicia contenedores ni altera archivos. Para este paso basta Python 3.13 sin optimizaciones.

```powershell
python -B .\tests\Bloque2\verificar.py
```

## Preparación para una ejecución nueva

Se usaron Windows, SDK 10.0.403, Python 3.13.17, Playwright 1.56.0 con Chromium 141.0.7390.37, Docker Desktop en modo Linux, motor 29.9.2 y Compose 5.6.1. El ejecutor descarga la imagen fijada de k6 2.4.0. Requiere acceso a las imágenes y paquetes en la primera preparación. SQL Server y el ERP de prueba se despliegan dentro de cada proyecto.

Los comandos siguientes solo usan datos sintéticos. La semilla, la simulación de caída, las alteraciones de inventario y la prueba de migración corresponden a laboratorios desechables. Conservar las marcas en `artifacts` y las carpetas temporales hasta detener los servicios. El laboratorio revisa proyecto Compose, base y puerto de loopback. No apuntar los scripts a LocalDB, otra instalación o un motor remoto. No usar `python -O`.

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:B2_RUN = [guid]::NewGuid().ToString('N').Substring(0,12)
$carpeta = Join-Path $PWD "artifacts\b2-local\$env:B2_RUN"
$build = Join-Path $carpeta 'build'
$py = Join-Path $PWD 'artifacts\capture-venv\Scripts\python.exe'
function Confirmar-Ejecucion {
    if ($LASTEXITCODE -ne 0) { throw "Código de salida $LASTEXITCODE" }
}
function Invoke-PruebaBloqueDos {
    param([string]$Caso)
    & $py -B ".\tests\Bloque2\$Caso.py" @args
    Confirmar-Ejecucion
}
docker context show
Confirmar-Ejecucion
git status --short --branch
git rev-parse HEAD
if (!(Test-Path -LiteralPath $py)) {
    python -m venv .\artifacts\capture-venv
    Confirmar-Ejecucion
}
& $py -m pip install -r .\docker\capture-requirements.txt
Confirmar-Ejecucion
& $py -m playwright install --only-shell chromium
Confirmar-Ejecucion
foreach ($modo in 'Debug','Release') {
    dotnet build .\PortalPedidos.slnx -c $modo --artifacts-path $build
    Confirmar-Ejecucion
}
foreach ($proyecto in 'tests\CatalogCheck\CatalogCheck.csproj','tests\Bloque2\Contratos\Contratos.csproj','docker\RevisionComercial\RevisionComercial.csproj') {
    dotnet build $proyecto -c Release --artifacts-path $build
    Confirmar-Ejecucion
}
dotnet "$build\bin\CatalogCheck\release\CatalogCheck.dll"
Confirmar-Ejecucion
dotnet "$build\bin\Contratos\release\Contratos.dll"
Confirmar-Ejecucion
dotnet list .\PortalPedidos.slnx package --include-transitive
Confirmar-Ejecucion
dotnet list .\PortalPedidos.slnx package --vulnerable --include-transitive
Confirmar-Ejecucion
```

El identificador `B2_RUN` dirige los informes nuevos a `$carpeta\evidencia`. Guardar su valor si se cambia de terminal. Sin esa variable los scripts de medición usan las rutas originales de la entrega. El verificador sin la variable examina la evidencia incluida en `docs/bloque-2`.

## Referencia, candidato y migración

Usar la misma sesión. Cada `crear` genera un proyecto nuevo y aplica una única vez la semilla con 500 códigos TC y TP adicionales. El control se construye desde el objeto local `fb7c9fdaf6978809b5b3308c20571ef0e37735ab` con las referencias de paquetes de esta copia. El candidato utiliza los archivos actuales, incluidos los nuevos que Git no ignora.

```powershell
foreach ($fase in 'antes','despues') {
    Invoke-PruebaBloqueDos laboratorio $fase crear
    try {
        Invoke-PruebaBloqueDos casos $fase acceso mvc
        Invoke-PruebaBloqueDos medir $fase lineas escrituras base ampliar compacto
        if ($fase -eq 'antes') {
            Invoke-PruebaBloqueDos actualizar transporte
            Invoke-PruebaBloqueDos sincronizacion antes
        } else {
            Invoke-PruebaBloqueDos interfaz despues final
            Invoke-PruebaBloqueDos revision despues final
            Invoke-PruebaBloqueDos competencia despues
            Invoke-PruebaBloqueDos visual
            Invoke-PruebaBloqueDos conciliar
        }
    } finally {
        Invoke-PruebaBloqueDos laboratorio $fase detener
    }
}
Invoke-PruebaBloqueDos resumen
```

`actualizar transporte` sustituye el binario solo dentro del clon de control después de medirlo. Compara huellas de los pedidos, líneas y mensajes antes y después de migrar. Con el árbol actual aplica juntas las dos migraciones. Los archivos `migracion-revision` y `migracion-final` documentan los pasos intermedios originales. Para comprobar una actualización nueva se usa la huella de `migracion-transporte`. El nombre `antes-atomicidad` identifica el clon ya actualizado. La prueba no espera que el binario anterior contenga las reglas nuevas.

En ambas copias instrumentadas el worker periódico de catálogo queda desactivado en la configuración generada para poder contar cada lectura manual. El proceso Outbox se mantiene. La suite de captura siguiente usa los servicios con su configuración normal. Las cargas y tiempos pueden variar según el equipo, su reloj y el resto de trabajo en Docker.

## Casos aislados, cartera y mezcla de usuarios

```powershell
Invoke-PruebaBloqueDos laboratorio regresiones crear
try {
    Invoke-PruebaBloqueDos regresiones
    Invoke-PruebaBloqueDos sincronizacion regresiones
} finally {
    Invoke-PruebaBloqueDos laboratorio regresiones detener
}

$subred = & $py -B -c "import sys; sys.path.insert(0,'performance'); from lab import free_subnet; print(free_subnet())"
Confirmar-Ejecucion
$previos = @(Get-ChildItem .\artifacts -Directory | Select-Object -ExpandProperty Name)
& .\docker\Test-Capture.ps1 -Python $py -Portfolio -Subnet $subred
$captura = @(Get-ChildItem .\artifacts -Directory -Filter 'portalpedidos-capture-*' |
    Where-Object { $_.Name -notin $previos })
if ($captura.Count -ne 1) { throw 'Identifica el informe de captura de esta ejecución' }
Invoke-PruebaBloqueDos resumen despues $captura[0].Name

& .\scripts\Test-Performance.ps1 -Profile Baseline -Scenario All -Users 5 -Seconds 60 -Data Small -Seed 2027 -Repeat 3 -Python $py
$mixto = @(Get-ChildItem .\artifacts -Directory -Filter 'portalpedidos-perf-*' |
    Where-Object { $_.Name -notin $previos })
if ($mixto.Count -ne 1) { throw 'Identifica el informe mixto de esta ejecución' }
Invoke-PruebaBloqueDos resumen mixto $mixto[0].Name
Invoke-PruebaBloqueDos verificar
git diff --check
Confirmar-Ejecucion
Get-ChildItem "$carpeta\evidencia"
```

El perfil de rendimiento crea un laboratorio privado, conserva sus informes y por defecto retira sus propios contenedores temporales. Para inspeccionarlo después de la prueba usar `-Keep`. La ejecución de cierre conservó los volúmenes y detuvo solo los servicios de prueba. Las ejecuciones de captura conservan los suyos. Si una prueba falla, revisar el primer error y el identificador generado. No repetir la semilla ni combinar resultados de proyectos distintos para completar una ronda.

Para una lectura independiente de los informes entregados en otra terminal, dejar `B2_RUN` sin definir. Los [criterios](README.md), [contratos y reversión](DECISIONES-TECNICAS.md) y [resultados medidos](RENDIMIENTO-ANTES-DESPUES.md) indican el alcance. No se necesitan credenciales del equipo de ventas.
