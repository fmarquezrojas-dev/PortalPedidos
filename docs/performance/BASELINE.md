# Línea base de PortalPedidos · Bloque 1

Mediciones locales del 12 de diciembre de 2026 en Lima. Los identificadores horarios de los CSV están en UTC. Se evaluó `fb7c9fdaf6978809b5b3308c20571ef0e37735ab` con las modificaciones locales de mantenimiento del [inventario](ENVIRONMENT.md). El proyecto no contiene un commit de estas modificaciones. Se emplearon Release, ASP.NET Core y EF Core 10.0.16, SQL Server Developer 16.0.4225.2 y k6 2.4.0 en Docker Desktop. El entorno ASP.NET es Development por las protecciones de DockerDemo. [Reproducción](README.md) · [Escenarios](TEST-SCENARIOS.md) · [Medición](METHODOLOGY.md) · [Diagnóstico](BOTTLENECKS.md)

**Resultado principal.** El portal aceptó el lote de 1.000 con un p95 de confirmación local de 24,28 ms. La confirmación definitiva tardó hasta 514,32 segundos en el percentil 95. La cola explica casi toda esa demora. Se conservan el incumplimiento de edición en la primera caída del ERP y las anomalías de reloj que limitan la precisión de los tiempos.

## Cobertura y veredicto de las mediciones

| Conjunto | Corridas | Solicitudes | Checks correctos | Operaciones correctas | Nuevas confirmaciones | Salidas k6 0 / 99 |
|---|---:|---:|---:|---:|---:|---:|
| Pruebas | 17 | 42.159 | 86.034 | 35.025 | 2.040 | 16 / 1 |
| Calentamientos | 7 | 373 | 646 | 261 | 12 | 7 / 0 |
| Total | 24 | 42.532 | 86.680 | 35.286 | 2.052 | 23 / 1 |

Los 24 informes k6 conciliaron. Hubo cero checks fallidos, cero errores inesperados observados en el cliente y cero conflictos comerciales en esas corridas. Los 403 y 409 de las regresiones de permisos y concurrencia se comprobaron aparte. El recuento de nuevas confirmaciones excluye las semillas y las pruebas de navegador. No se detectaron pérdidas, duplicados, reservas excedentes ni diferencias financieras o de inventario. Se compara el saldo neto reservado por producto. La tasa HTTP de k6 no cubre los incidentes del trabajador en segundo plano.

**Se incumplió un objetivo.** La edición de diez pedidos con el ERP detenido a las 05:08:41 dio p95 de **2.304,29 ms** sobre un objetivo estricto de 1.000 ms. La repetición dio 18,92 ms. Se incluyen ambas, sin promediar sus percentiles. La discrepancia de relojes afecta a la precisión y se observó además un error SQL temporal en otra prueba de Chromium. [Causas y limitaciones](BOTTLENECKS.md)

## Serie Small original

Proyecto `2a6730c370e74cd5`, semilla 2027, 100 clientes, 100 productos, 100 existencias y 500 pedidos históricos. Las 19 corridas, incluidos cinco calentamientos, hicieron 38.765 solicitudes. El lote de 1.000 se ejecutó tras reiniciar los tres servicios del mismo proyecto y verificar la primera sincronización. Se preservaron las bases y se reiniciaron procesos, cachés de aplicación y estadísticas del motor. La numeración pública tiene huecos de una transacción de preparación revertida. Los conteos finales fueron 2.491 pedidos confirmados, 2.491 mensajes exitosos, 2.491 recibos y 7.473 estados. Se conciliaron los importes y las reservas acumuladas.

| Inicio UTC | Perfil | VU máximos | Duración objetivo | Solicitudes | Solicitudes/s | Operaciones/min | Pedidos nuevos |
|---|---|---:|---:|---:|---:|---:|---:|
| 05:03:50 | Smoke All | 4 | 1 vuelta | 41 | 21,99 | 933,08 | 1 |
| 05:04:19 | Baseline 1 | 5 | 60 s | 1.897 | 28,56 | 1.570,66 | 30 |
| 05:05:33 | Baseline 2 | 5 | 60 s | 1.897 | 28,57 | 1.571,28 | 30 |
| 05:15:46 | Load | 50 | 60 s | 8.449 | 126,99 | 6.960,44 | 155 |
| 05:18:16 | Spike | 20 | 45 s | 2.679 | 52,19 | 2.849,65 | 43 |
| 05:19:45 | Soak breve | 5 | 90 s | 2.807 | 28,37 | 1.564,13 | 44 |
| 05:22:06 | Stress Search | 100 | 60 s | 5.534 | 83,26 | 4.815,32 | 0 |

Las tasas usan la duración efectiva de k6. Una operación es un paso comprobado, por ejemplo una búsqueda o un POST. Todas las solicitudes incluyen también tráfico auxiliar. Los perfiles temporizados incluyen una pausa de un segundo por vuelta. Stress midió login y 2.617 búsquedas de cada tipo, con p95 de 7,02 ms para clientes y 6,89 ms para productos. No demuestra capacidad de escritura para 100 personas.

**Recuperación y recursos.** En Spike, los p95 de los tercios inicial, central y final fueron 15,47, 11,96 y 14,22 ms. Cambió la mezcla de operaciones y quedó un pedido pendiente tras k6. En Soak los p95 fueron 14,36, 16,39 y 13,91 ms. El portal pasó de 224,6 a 221,3 MiB entre las muestras extremas en el tiempo. Noventa segundos no permiten descartar fugas. En Load los máximos muestreados del portal, ERP y SQL fueron 239,44 %, 26,94 % y 146,84 % de CPU y 258,4, 104,6 y 1.063,9 MiB. Un 100 % de CPU equivale aproximadamente a un procesador lógico. [Todos los perfiles y recursos](runs.csv)

## Comparación por operación

Cada columna informa el p95 en ms de una corrida. S1, S2, Medium y Large son Baseline All de cinco VU y 60 s con calentamiento. Load corresponde a Small con escalones de 5, 10, 25 y 50. El objetivo aplica a cada operación por separado. El guion indica que no se configuró un umbral específico para esa ruta. [Distribuciones completas con cantidad, media, mediana, p90, p95, p99 y máximo](scenarios.csv)

| Operación | S1 | S2 | Load | Medium | Large | Objetivo menor que |
|---|---:|---:|---:|---:|---:|---:|
| Login (POST) | 72,52 | 105,69 | 271,21 | 55,25 | 77,50 | — |
| Panel | 11,79 | 12,33 | 39,22 | 21,00 | 55,91 | — |
| Clientes | 10,94 | 11,07 | 31,92 | 11,17 | 12,50 | 800 |
| Buscar clientes | 6,98 | 6,98 | 21,70 | 6,16 | 15,50 | 500 |
| Buscar productos | 7,58 | 6,49 | 17,85 | 7,72 | 27,35 | 500 |
| Inventario | 11,59 | 10,07 | 32,96 | 13,65 | 33,36 | 800 |
| Pedidos | 10,52 | 9,71 | 33,32 | 16,49 | 45,74 | 800 |
| Detalle de pedido | 11,73 | 11,96 | 40,15 | 10,02 | 11,16 | 800 |
| Crear borrador | 27,15 | 22,85 | 136,11 | 21,57 | 32,34 | 1.000 |
| Editar borrador | 29,84 | 28,48 | 97,09 | 23,09 | 18,43 | 1.000 |
| Confirmar localmente | 20,29 | 21,87 | 90,66 | 17,89 | 16,81 | 1.500 |
| Integrar en el ERP (POST) | 28,24 | 11,02 | 43,44 | 15,30 | 15,51 | — |
| Detalle de integración | 10,01 | 7,64 | 27,54 | 7,09 | 8,36 | — |
| Atención operativa | 9,39 | 9,59 | 33,23 | 12,58 | 47,92 | — |
| Auditoría | 13,69 | 18,24 | 70,12 | 25,75 | 74,38 | — |

El POST al ERP procede de la actividad HTTP hasta cabeceras. La integración **completa** desde el encolado tuvo p95 de 6,163 s en S1, 6,634 s en S2, 44,123 s en Load, 6,226 s en Medium y 7,477 s en Large. [Fuente del POST y tiempo completo](outbox.csv)

| Baseline | Pedidos al inicio | Solicitudes | Solicitudes/s | Operaciones/min | Confirmados | Portal / ERP / SQL, pico MiB | Esperas SQL, eventos / ms |
|---|---:|---:|---:|---:|---:|---|---|
| S1 | 503 | 1.897 | 28,56 | 1.570,66 | 30 | 179,2 / 98,8 / 788,9 | 21 / 4 |
| S2 | 533 | 1.897 | 28,57 | 1.571,28 | 30 | 192,9 / 110,4 / 804,6 | 4 / 1 |
| Medium | 5.002 | 1.854 | 27,95 | 1.540,24 | 28 | 236,3 / 104,9 / 880,2 | 20 / 861 |
| Large | 20.002 | 1.756 | 26,39 | 1.450,73 | 28 | 311,3 / 110,0 / 1.095,7 | 15 / 611 |

Medium y Large terminaron con 5.030 y 20.030 pedidos respectivamente. Cada tamaño tuvo su propia base y un solo Baseline tras un Smoke de cinco sesiones. La variación de memoria disponible y los relojes descartan interpretar las diferencias pequeñas como mejoras. En Large el panel alcanzó 4.285,43 ms de máximo en k6 frente a 100,64 ms en la sonda del servidor.

## Sincronización del catálogo

Cada columna manual corresponde a otro proceso de mantenimiento. La primera ejecución de cada laboratorio nuevo inserta las colecciones. La segunda y tercera repiten la misma versión. En el Small original la carga ya existía al comenzar la serie manual. Para comparar el trabajador en caliente se utiliza el evento observado en cada Baseline, con la aplicación en marcha y posibles cambios reales por reservas. [Duraciones y transacciones manuales](catalog.csv) · [Sondas del trabajador y rutas](ef.csv)

| Proyecto | Versión medida | Bytes por GET | Manual 1 / 2 / 3, ms | Comandos por vez | Seguidas y guardadas por vez | Trabajador en Baseline, ms |
|---|---:|---:|---|---:|---:|---|
| Small original `2a6730c370e74cd5` | — | — | 1.070,18 / 1.031,61 / 1.019,04 | 13 | 301 | 198,48 / 106,70 |
| Small nuevo `255e390e31e54ed8` | 501 | 21.226 | 1.358,85 / 1.256,88 / 1.220,97 | 13 | 301 | Solo Smoke |
| Medium `336cb6be97034c86` | 5.001 | 372.929 | 3.304,72 / 1.885,99 / 1.468,89 | 125 | 5.001 | 674,47 |
| Large `43177aadb78a4d63` | 20.001 | 1.872.930–1.872.931 | 4.275,81 / 3.046,44 / 2.871,17 | 601 | 25.001 | 1.659,72 |

La fila adicional es el estado de sincronización. Large llegó a 10.000 productos y 10.000 existencias y ocupó el 89,3 % del límite de 2 MiB. El tamaño de los nombres afecta a este margen. En las dos repeticiones Large la transacción duró 2.184,85 y 2.037,67 ms. No se descontó el coste de instrumentación. El ciclo funcional Small nuevo registró 41 solicitudes y 66 checks correctos. Se comprobó la identidad de sus dos JSON exportados por SHA-256.

## Outbox original

Tiempos en segundos salvo el POST al ERP, en ms. La generación usa el cronómetro de Windows. La ventana va del primer encolado a la última finalización. El residual empieza en el último encolado. No sumar generación y ventana. El primer sondeo de pendientes se hizo después de k6. [Distribuciones y reintentos](outbox.csv)

| Lote | Generación | Ventana | Residual | Mensajes/min | p95 adquirir | p95 POST ms | p95 total | Pico pendiente observado |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 3,287 | 1,482 | 1,300 | 404,86 | 1,292 | 9,914 | 1,308 | 0 |
| 50 | 2,439 | 25,140 | 23,870 | 119,33 | 23,863 | 22,518 | 23,875 | 40 |
| 100 | 3,308 | 51,954 | 49,629 | 115,49 | 49,645 | 10,946 | 49,658 | 90 |
| 500 | 14,049 | 285,757 | 271,571 | 104,98 | 261,600 | 12,630 | 261,613 | 480 |
| 1.000 | 30,711 | 571,075 | 542,057 | 105,07 | 514,299 | 12,121 | 514,316 | 953 |
| 10 con caída A | 0,949 | 35,225 | 35,050 | 17,03 | 1,090 | 10,412 | 35,203 | 10 |
| 10 con caída B | 0,994 | 37,157 | 36,986 | 16,15 | 7,750 | 28,883 | 37,149 | 10 |

En el lote corto, la posición del sondeo y la finalización del muestreo de recursos influyen especialmente en los tiempos. Su tasa de 404,86 no representa un ritmo sostenible. En 1.000 hubo 9.012 solicitudes HTTP, 25.016 comprobaciones correctas y 1.000 POST al ERP. El pendiente más antiguo alcanzó 541,18 s. Mediana total de 274,083 s, p99 de 537,101 s y máximo de 542,090 s. Ningún lote normal requirió reintentos.

En ambas caídas se observaron diez mensajes inciertos, veinte intentos adicionales por lote y recuperación de los diez pedidos. El drenaje medido desde la orden de arranque tardó 34,963 s y 32,115 s. Los POST incluyen intentos sin éxito y la consulta por referencia es una operación distinta. Se conservaron los dos resultados. La primera caída incumplió el p95 de edición. Ningún lote acabó con pendientes, rechazos ni mensajes en revisión. En Load, tras los 155 envíos quedaron 82 pendientes al terminar k6 y el último se completó 47,609 s después de encolarse el último mensaje.
