# Informe de cierre del Bloque 1 · PortalPedidos

12 de diciembre de 2026, Lima · Rama `entrega/captura-atencion-cartera` · HEAD `fb7c9fdaf6978809b5b3308c20571ef0e37735ab`

## 1. Resumen ejecutivo

El laboratorio reproduce las operaciones comerciales mediante Identity, MVC, SQL Server y el ERP simulado. Hay una diferencia de varios órdenes de magnitud entre confirmar localmente y obtener la aceptación definitiva durante una ráfaga. En el lote de 1.000, los p95 respectivos fueron 24,28 ms y 514,316 s. Las pruebas de caída señalan además un incumplimiento de latencia que se conserva como tal. Las recomendaciones se limitan a la siguiente evaluación. No se modificaron los trabajadores, sus intervalos, las transacciones, la idempotencia, los índices ni las reglas comerciales.

## 2. Estado inicial

La solución tenía cinco proyectos. El documento de instrucciones aparecía sin seguimiento y ocupaba también el punto de entrada de Portal.Web. La primera sesión guardó una copia en `artifacts/b1-local/Program.cs.original` y recuperó el C# de HEAD. Al reanudar se verificaron el SHA-256 del respaldo y las instrucciones, las seis modificaciones sobre HEAD, los informes y el laboratorio detenido con 1.491 confirmaciones. Se reutilizó su SQL y se preservó la evidencia de la primera sesión. [Inventario del entorno](ENVIRONMENT.md)

## 3. Problemas y causas

- El compilador desconocía que `Fail` siempre termina lanzando una excepción. Eso explicaba las cuatro CS8602.
- Identity 10.0.12 presentaba avisos NU1902 y NU1903. Se conservan inventarios NuGet anteriores y posteriores.
- Durante la primera preparación se mezcló un mensaje de USE con el JSON y faltó QUOTED_IDENTIFIER para los índices filtrados. Se corrigió el uso de sqlcmd.
- El caso de respuesta perdida de Chromium pidió para el día 11 y envió el día 12. La validación real de fecha local rechazó el borrador con ORDER_INVALID.
- La espera de adquisición del Outbox y las escrituras repetidas de catálogo se midieron directamente. El [análisis del p95](BOTTLENECKS.md) separa el fallo registrado y la incertidumbre del reloj.

## 4. Archivos creados

| Ubicación | Archivos |
|---|---|
| Raíz | `PROGRESO_BLOQUE_1.md`. El archivo `bloque_1.md` ya existía. |
| Automatización | `scripts/Test-Performance.ps1`, `.github/workflows/performance.yml` |
| `performance/` | `compose.perf.yaml`, `lab.py`, `measure.py`, `run.py`, `summarize.py`, `Probe.cs` |
| `performance/data/` | `catalog.sql`, `history.sql`, `integrity.sql`, `diagnostics.sql` |
| `performance/k6/` | `config.js`, `session.js`, `orders.js`, `main.js` |
| `tests/CatalogCheck/` | `CatalogCheck.csproj`, `Program.cs` |
| `docs/performance/` | `README.md`, `ENVIRONMENT.md`, `METHODOLOGY.md`, `TEST-SCENARIOS.md`, `BASELINE.md`, `BOTTLENECKS.md`, `INFORME.md` |
| Resultados reducidos en ese directorio | `runs.csv`, `scenarios.csv`, `outbox.csv`, `catalog.csv`, `ef.csv`, `queries.csv`, `nuget.csv` |

Las capturas de diagnóstico y los JSON completos se conservan localmente en `artifacts/`, fuera de Git. Los secretos de laboratorio permanecen en directorios privados de las instalaciones conservadas.

## 5. Archivos modificados sobre HEAD

`README.md`, `docker/capture_browser.py`, `src/Portal.Infrastructure/Synchronization/ErpCatalogValidator.cs`, `src/Portal.Infrastructure/Portal.Infrastructure.csproj`, `src/Portal.Web/Portal.Web.csproj` y `src/ErpSimulator.Api/ErpSimulator.Api.csproj`. El archivo `src/Portal.Web/Program.cs` coincide con HEAD.

## 6. Cambios y justificación

Se documentó el contrato de salida con `DoesNotReturn` y se retiraron supresiones de nulabilidad. Las pruebas con reinicio del ERP solicitan el día siguiente a la fecha que propone el servidor. El navegador registra el instante de creación y la fecha persistida. El generador y la instrumentación se ejecutan en una copia privada, con servicios etiquetados y sin puertos publicados. Las sondas miden comandos y transacciones EF, seguimiento, escrituras, HTTP y muestras del motor. El ejecutor valida identidad antes de cargar o limpiar. La consolidación admite las primeras mediciones sin completar artificialmente datos ausentes.

## 7. Dependencias

Se alinearon Identity y EF Core de 10.0.12 a 10.0.16. Entre las transitivas, SqlClient pasó de 6.1.6 a 6.1.8 y SNI de 6.0.2 a 6.0.3. PKCS siguió en 10.0.13. La auditoría registró 68 paquetes únicos, cinco directos, dos afectados antes y cero después, cero obsoletos y veinte con parches disponibles. El runtime de Windows sigue en 10.0.14 y requiere mantenimiento independiente. Los números de rendimiento corresponden exclusivamente a los binarios parcheados. [Versiones resueltas](nuget.csv) · [Fuentes oficiales y justificación](ENVIRONMENT.md)

## 8. Pruebas realizadas y resultados

| Comprobación | Resultado observado |
|---|---|
| CatalogCheck | Dos catálogos aceptados, incluido el de 10.000 clientes. Diez rechazados con CATALOG_INVALID, incluido el de 10.001 códigos únicos. |
| Test-Capture -Portfolio | Salida 0 en `64b97d30b4ba`, seis JSON. HTTPS, antiforgery, cookies, sesión persistida, ocho grupos HTTP sin fallos y Chromium 141.0.7390.37. |
| Edición, atención y cartera | Edición concurrente 409, operador sin permiso de edición 403, cinco categorías de atención y 22 revisiones paginadas. Revocación y vencimiento con 409, dos líneas preservadas y cero mensajes por borrador. Cuatro instantes en los límites horarios de Lima comprobados con reloj controlado. |
| Respuesta perdida | La prueba final persistió fecha 13 para el borrador del 12. Submit devolvió error de conexión, Lookup recuperó la aceptación por referencia. Un mensaje, un recibo y reserva de siete unidades. Las repeticiones no duplicaron efectos. |
| Perfiles k6 | Smoke, Baseline, Load, Stress, Spike y Soak breve. 17 pruebas y siete calentamientos. 42.532 solicitudes y 86.680 checks correctos. 2.052 pedidos nuevos confirmados, incluidos 12 de calentamiento. Todas las corridas conciliaron. Una incumplió el umbral de edición. |
| Aislamiento y automatización | Prepare y Clean explícitos en Medium, limpieza automática en Large y en el Smoke funcional de Small. Los JSON exportados fueron idénticos por SHA-256. actionlint 1.7.12 validó los dos workflows. El modo funcional de CI se ejecutó localmente. |

**Dos incidencias anteriores siguen en la evidencia.** En `c2dfda4d5d15` se cruzó la medianoche de Lima con la fecha solicitada ya vencida. Se reprodujeron los instantes 23:59:46 y 00:00:09 en una prueba determinista del cálculo corregido, además del cambio de año y febrero bisiesto. La captura final comprobó la fecha persistida y el envío sin esperar a otra medianoche real. En `bba5dbecbd89` se superó la validación de fecha, pero una inversión temporal causó SQL 547 al cerrar un Lookup. Se conservó el intento. Tras vencer la concesión y reanudar la captura, el trabajador lo marcó INTERRUPTED y recuperó la aceptación sin duplicar la reserva. [Cronología del incidente](BOTTLENECKS.md)

## 9. Rendimiento por escenario

P95 en milisegundos con cinco usuarios durante 60 segundos. Small corresponde a la primera de sus dos mediciones. Las tres ejecuciones tuvieron cero errores inesperados en k6. El envío al ERP mide el POST hasta las cabeceras. La espera completa figura aparte.

| Operación | Small | Medium | Large |
|---|---:|---:|---:|
| Inicio de sesión | 72,52 | 55,25 | 77,50 |
| Panel | 11,79 | 21,00 | 55,91 |
| Listado de clientes | 10,94 | 11,17 | 12,50 |
| Buscar clientes | 6,98 | 6,16 | 15,50 |
| Buscar productos | 7,58 | 7,72 | 27,35 |
| Inventario | 11,59 | 13,65 | 33,36 |
| Listado de pedidos | 10,52 | 16,49 | 45,74 |
| Detalle | 11,73 | 10,02 | 11,16 |
| Crear borrador | 27,15 | 21,57 | 32,34 |
| Editar borrador | 29,84 | 23,09 | 18,43 |
| Confirmar localmente | 20,29 | 17,89 | 16,81 |
| Enviar al ERP | 28,24 | 15,30 | 15,51 |
| Detalle de integración | 10,01 | 7,09 | 8,36 |
| Atención | 9,39 | 12,58 | 47,92 |
| Auditoría | 13,69 | 25,75 | 74,38 |

El rendimiento global fue de 28,56, 27,95 y 26,39 solicitudes/s. La [línea base](BASELINE.md) añade la segunda medición Small, Load, tamaños de muestra, tasas, recursos y objetivos. Las distribuciones de todas las corridas están en [scenarios.csv](scenarios.csv).

## 10. Rendimiento del Outbox

| Pedidos | Mensajes/min | p95 hasta adquirir, s | p95 hasta completar, s |
|---:|---:|---:|---:|
| 10 | 404,86 | 1,292 | 1,308 |
| 50 | 119,33 | 23,863 | 23,875 |
| 100 | 115,49 | 49,645 | 49,658 |
| 500 | 104,98 | 261,600 | 261,613 |
| 1.000 | 105,07 | 514,299 | 514,316 |

El lote corto depende de cuándo se inicia el sondeo. En 1.000, generar las operaciones tomó 30,711 s en Windows. El primer sondeo encontró 953 pendientes. La ventana entre el primer encolado y el último cierre fue de 571,075 s, con 542,057 s después de la última entrada. Las ventanas se solapan. Los cinco lotes normales completaron sin reintentos. En cada una de las dos caídas se recuperaron los diez mensajes inciertos, con veinte intentos adicionales. Tras ordenar el arranque del ERP se observó el vaciado en 34,963 y 32,115 s. [Distribuciones del Outbox](outbox.csv)

## 11. Sincronización del catálogo

| Perfil nuevo | Clientes / productos / históricos | Comandos EF | Entidades guardadas | Repeticiones de igual versión, ms |
|---|---|---:|---:|---|
| Small | 100 / 100 / 500 | 13 | 301 | 1.256,88 y 1.220,97 |
| Medium | 1.000 / 2.000 / 5.000 | 125 | 5.001 | 1.885,99 y 1.468,89 |
| Large | 5.000 / 10.000 / 20.000 | 601 | 25.001 | 3.046,44 y 2.871,17 |

Cada producto tuvo una existencia. La columna final corresponde a procesos de mantenimiento separados. El trabajador en caliente durante Baseline registró 198,48 y 106,70 ms en el Small original, 674,47 en Medium y 1.659,72 en Large. Las fechas de observación se actualizan incluso cuando la versión permanece igual. Se respetaron los límites de tamaño. [Mediciones de los cuatro proyectos](catalog.csv)

## 12. Cuellos de botella confirmados por gravedad

1. **Espera del Outbox.** A partir de 500 pedidos se observaron unos 105 mensajes por minuto. Las separaciones entre grupos de diez representaron el 94,2 % de la ventana de 1.000.
2. **Catálogo completo.** Large escribió 25.001 entidades por repetición con versión igual. Durante el lote de 1.000 en Small se omitió una sincronización por bloqueo exclusivo no disponible. Las ocho siguientes sí se completaron.
3. **Conteo por estado para supervisores.** La consulta que usa visibilidad propia o de equipo pasó de unas 1.075 lecturas lógicas por ejecución en Small 1 a 41.056 en Large. El listado y el panel comparten esa forma de consulta. [Planes y diagnóstico](BOTTLENECKS.md) · [DMV](queries.csv) · [EF por ruta](ef.csv)

## 13. Riesgos pendientes

La primera caída del ERP dejó un p95 de edición de **2.304,29 ms** frente al objetivo de 1.000 ms. La repetición dio 18,92 ms. El máximo individual de 4.175,84 ms supera incluso los 949 ms que Windows midió para el proceso completo. El reloj del invitado presentó saltos. Se conserva el fallo con salida 99 y sin corrección numérica. No se ha identificado el mecanismo exacto de la discontinuidad. El error SQL 547 de la captura separada demuestra además un riesgo funcional del orden temporal. El catálogo Large alcanzó el 89,3 % del límite HTTP y queda menos margen si aumentan las descripciones.

## 14. Límites de interpretación

Un único equipo Windows con memoria compartida, Docker Desktop, entorno Development, datos sintéticos, cartera abierta para k6, simulador local e instrumentación adicional. Medium y Large tuvieron una línea base cada uno. Stress de 100 usuarios midió búsquedas e inicio de sesión. El ensayo sostenido de 90 s es insuficiente para descartar fugas. Los máximos muestreados de recursos pueden perder picos. Faltan trazas por solicitud para atribuir cada salto del reloj y planes de Large para confirmar la estrategia del optimizador. No se ejecutaron workflows remotos ni se repitió la comparación histórica opcional de migraciones ya documentada en [VALIDATION](../../docker/VALIDATION.md).

## 15. Reproducción desde PowerShell

Desde la raíz, con los [requisitos y la secuencia completa de perfiles y lotes](README.md), estos comandos crean instalaciones nuevas. Usar una subred libre si Compose no puede asignarla. El ensayo final de navegador usó 10.247.213.0/24. La red de esa ejecución se conserva.

```powershell
dotnet build PortalPedidos.slnx --artifacts-path artifacts/b1-local/build-final -c Debug --no-incremental -m:2 -nr:false -v:minimal
dotnet build PortalPedidos.slnx --artifacts-path artifacts/b1-local/build-final -c Release --no-incremental -m:2 -nr:false -v:minimal
dotnet run --project tests/CatalogCheck -c Release --artifacts-path artifacts/b1-local/build-final
$pythonCaptura = (Resolve-Path .\artifacts\capture-venv\Scripts\python.exe).Path
.\docker\Test-Capture.ps1 -Python $pythonCaptura -Portfolio
.\scripts\Test-Performance.ps1 -Profile Smoke -Data Small -FunctionalOnly -Export .\artifacts\copia
.\scripts\Test-Performance.ps1 -Profile Baseline -Data Small -Users 5 -Seconds 60 -Repeat 2
.\scripts\Test-Performance.ps1 -Profile Baseline -Data Medium -Users 5 -Seconds 60
.\scripts\Test-Performance.ps1 -Profile Baseline -Data Large -Users 5 -Seconds 60
.\scripts\Test-Performance.ps1 -Scenario Outbox -Batch 1000
git diff --check
```

El comando de lote independiente empieza con la semilla limpia. Para repetir la serie con el acumulado original, seguir el orden con `-RunId` del [procedimiento](README.md). Para regenerar los CSV de esta medición desde los JSON locales, sin lanzar tráfico ni sobrescribir resultados, ejecutar

```powershell
$destino = Join-Path .\artifacts ("resumen-" + (Get-Date -Format yyyyMMdd-HHmmss))
python -B performance/summarize.py 2a6730c370e74cd5 336cb6be97034c86 43177aadb78a4d63 255e390e31e54ed8 --output $destino
```

## 16. Compilación final

Los cinco proyectos compilaron sin incremento con 0 errores y 0 advertencias en Debug y Release. Los tiempos fueron 12,05 y 6,20 s. Las entradas iniciales registraron doce advertencias por configuración, incluidas repeticiones del restaurador. Ver `final-Debug.log`, `final-Release.log` y `catalog-final.log` en `artifacts/b1-local/`.

## 17. Conservación de la instalación habitual

Los controles de solo lectura de SQL local dieron 13 pedidos, 10 mensajes, 6 recibos y 13 unidades reservadas antes y después. Coincidieron las fechas de creación de ambas bases, las huellas de configuración, los identificadores y las fechas de parada de los tres contenedores de la demo y la creación de sus dos volúmenes. Los controles son parciales y no equivalen a comparar cada fila. La demo habitual siguió detenida. Después del reinicio de Windows se inició Docker Desktop para comprobar las identidades y se volvió a detener sin iniciar contenedores.

Se preservó el laboratorio Small original detenido con 2.491 confirmaciones, sus volúmenes, imágenes, red y copia privada. Las capturas anterior, interrumpida y satisfactoria también se conservaron detenidas. Se retiraron solo los tres laboratorios de rendimiento nuevos y desechables. Controles locales en `artifacts/b1-local/control-reanudacion.txt` y `control-final.txt`.

## 18. Recomendaciones para el Bloque 2

Priorizar la estabilidad de los relojes antes de comparar latencias. Medir por separado la carga inicial, el catálogo sin cambios y el que incluye modificaciones reales. Conservar la vigencia de la observación, el tratamiento de bajas, la coherencia de precios y reservas y el rechazo de instantáneas antiguas. Repetir el escenario de supervisión midiendo lecturas y planes por rol. Reservar cualquier cambio del algoritmo del Outbox para su bloque específico. No se inició el Bloque 2.

## 19. Git y revisión pendiente

La rama y HEAD se conservaron. Hay seis archivos modificados y 34 sin seguimiento, incluidos 33 creados para el bloque y el documento de instrucciones preexistente. Nada en el área de preparación. Se revisaron los cambios y los archivos nuevos, el formato, los enlaces y patrones de credenciales. Los datos sin procesar siguen en rutas ignoradas. No se hicieron commits, push, pull requests ni ejecución remota.

## 20. Veredicto

**COMPLETADO CON LIMITACIONES.** La línea base es reproducible para comparar el comportamiento local. El alcance funcional se verificó y la conciliación de todos los ensayos k6 fue correcta. Quedan documentados un objetivo p95 incumplido, una inversión temporal que interrumpió un intento, un ensayo sostenido breve y las limitaciones de una sola máquina. Estos resultados no certifican capacidad de producción ni cumplimiento universal de latencias.
