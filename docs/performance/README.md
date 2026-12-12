# Bloque 1 · Rendimiento de PortalPedidos

El [informe de cierre](INFORME.md) recoge los 20 puntos del bloque. La [línea base](BASELINE.md) contiene los resultados medidos y los objetivos incumplidos. El [análisis de cuellos de botella](BOTTLENECKS.md) distingue observaciones e hipótesis. Consulta también el [inventario y auditoría](ENVIRONMENT.md), el [método](METHODOLOGY.md) y los [escenarios por perfil](TEST-SCENARIOS.md).

## Ejecutar desde la terminal de Visual Studio

Se requiere Git, PowerShell 5.1 o posterior, Python 3.13 y Docker Desktop con contenedores Linux x64 y Compose compatible con !reset. El SDK de .NET 10 y Playwright son necesarios para las regresiones locales. La primera ejecución descarga imágenes y paquetes. Las pruebas se dirigen a una red interna de Docker. Desde la raíz del repositorio:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-Performance.ps1 -Profile Smoke
```

El modo Test crea y elimina su entorno. Para conservarlo usa `-Keep`. Los informes quedan en `artifacts/portalpedidos-perf-<id>/`. `-Export .\artifacts\copia` guarda una segunda copia de los JSON bajo el nombre de proyecto. El fichero environment.json recoge versión, tamaños y tres sincronizaciones. Cada JSON de prueba conserva métricas, muestras, cola, tiempos SQL, contadores de integridad, resultado de umbrales y código k6. El ejecutor muestra el identificador de 16 caracteres del laboratorio.

## Reproducir la serie

```powershell
.\scripts\Test-Performance.ps1 -Action Prepare -Data Small -Seed 2027
$labId = Read-Host 'Identificador que acaba de mostrar Prepare'
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Smoke
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Baseline -Users 5 -Seconds 60 -Repeat 2
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 10
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 50
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 100
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 10 -Outage
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 500
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 10 -Outage
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Load -Users 50 -Seconds 60
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Spike -Users 20 -Seconds 45
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Soak -Users 5 -Seconds 90
.\scripts\Test-Performance.ps1 -RunId $labId -Profile Stress -Scenario Search -Users 100 -Seconds 60
.\scripts\Test-Performance.ps1 -RunId $labId -Scenario Outbox -Batch 1000
```

Ejecuta cada comando después de que finalice el anterior. Si el ejecutor informa un umbral fallido, consulta `missed`, `failures` y `valid` en el JSON antes de continuar. La opción RunId reutiliza los datos del laboratorio y lo deja activo. Para limpiar, el ejecutor valida el identificador, etiquetas, red, servicios, montajes, ambas bases y la marca SQL. Elimina exclusivamente los contenedores, red, volúmenes, etiquetas de imágenes locales y directorio temporal de esa ejecución. Conserva los informes.

```powershell
.\scripts\Test-Performance.ps1 -Action Clean -RunId $labId
```

Para seleccionar una operación se usa `-Scenario`, por ejemplo `-Scenario Search -Profile Baseline -Users 2 -Seconds 30`. All requiere al menos cuatro sesiones. Outbox admite de 1 a 1.000 pedidos y usa el ejecutor de iteraciones fijas. El parámetro Seconds expresa el máximo para SMOKE y los lotes, y la duración objetivo para las cargas temporizadas.

## Volúmenes, exportación y consolidación

Ejecuta los tamaños de forma secuencial. Cada perfil temporizado añade un SMOKE de calentamiento. En una instalación desechable, los JSON permanecen en artifacts después de la limpieza. Para comparar varios ensayos de un tamaño conserva el primero con `-Keep` y utiliza su identificador como en la serie anterior.

```powershell
.\scripts\Test-Performance.ps1 -Action Prepare -Data Medium -Seed 2027
$mediumId = Read-Host 'Identificador que acaba de mostrar Prepare'
.\scripts\Test-Performance.ps1 -RunId $mediumId -Profile Baseline -Users 5 -Seconds 60
.\scripts\Test-Performance.ps1 -Action Clean -RunId $mediumId
.\scripts\Test-Performance.ps1 -Profile Baseline -Data Large -Users 5 -Seconds 60
.\scripts\Test-Performance.ps1 -Profile Smoke -Data Small -FunctionalOnly -Export .\artifacts\copia
```

Para consolidar, usa los identificadores de las carpetas locales de resultados que quieras incluir, separados por espacios. El directorio de salida debe ser nuevo. El [consolidador](../../performance/summarize.py) lee los JSON originales, distingue los calentamientos y conserva los fallos de umbral. Rechaza los informes incompletos, repetidos o de otra instalación.

```powershell
$ids = (Read-Host 'Identificadores de los laboratorios') -split '\s+'
$destino = Join-Path .\artifacts ("resumen-" + (Get-Date -Format yyyyMMdd-HHmmss))
python -B performance/summarize.py @ids --output $destino
```

## Compilación, auditoría y regresiones

```powershell
dotnet build PortalPedidos.slnx --artifacts-path artifacts/b1-local/build-final -c Debug --no-incremental -m:2 -nr:false -v:minimal
dotnet build PortalPedidos.slnx --artifacts-path artifacts/b1-local/build-final -c Release --no-incremental -m:2 -nr:false -v:minimal
dotnet run --project tests/CatalogCheck -c Release --artifacts-path artifacts/b1-local/build-final
dotnet restore PortalPedidos.slnx
dotnet list PortalPedidos.slnx package --include-transitive --no-restore
dotnet list PortalPedidos.slnx package --include-transitive --vulnerable --no-restore
dotnet list PortalPedidos.slnx package --include-transitive --deprecated --no-restore
dotnet list PortalPedidos.slnx package --include-transitive --outdated --highest-patch --no-restore
python -m venv artifacts/capture-venv
$pythonCaptura = (Resolve-Path .\artifacts\capture-venv\Scripts\python.exe).Path
& $pythonCaptura -m pip install -r docker/capture-requirements.txt
& $pythonCaptura -m playwright install --only-shell chromium
.\docker\Test-Capture.ps1 -Python $pythonCaptura -Portfolio
git diff --check
```

La suite de captura crea su propia instalación, elige un puerto de loopback y detiene sus servicios al terminar. Si Docker agotó las redes automáticas, añade `-Subnet` con una subred libre verificada para esa ejecución. Los ensayos de rendimiento seleccionan la subred automáticamente. El [workflow manual](../../.github/workflows/performance.yml) compila, prueba el validador e inspecciona k6 sin tráfico. Su opción smoke ejecuta la prueba funcional y ofrece los JSON como artefactos durante siete días. Las cargas elevadas se ejecutan localmente.
