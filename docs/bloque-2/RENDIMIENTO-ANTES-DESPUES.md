# Rendimiento antes y después · 12 de diciembre de 2026

El objetivo de evitar actualizaciones masivas se cumplió en las dos muestras. El coste visible es mayor tráfico al buscar y reabrir pedidos. Las tres rondas de cada recorrido se mantuvieron dentro de sus metas locales. La espera hasta el resultado del ERP se midió por separado.

## Comparación en el mismo equipo

El control reproduce el código comercial de `fb7c9fd` con los proyectos y el mantenimiento de dependencias del bloque 1. El candidato incluye los cambios locales del bloque 2. Ambos usan SQL Server 2022 16.0.4225.2, .NET e Identity 10.0.16 en Docker Desktop y k6 2.4.0. [Punto de partida](ESTADO-INICIAL.md) y [método de reproducción](REPRODUCIR.md). La rama pública `fe07cdf` y el informe externo se usaron como contexto. Sus mediciones quedan fuera de los cálculos.

La semilla base contiene 510 clientes, 530 productos y 530 existencias. El conjunto compacto tiene 5.000, 10.000 y 10.000, con códigos como nombres para los registros añadidos. Esta presentación permite medir ambos binarios con el mismo volumen. La muestra larga se probó aparte en los dos. Los escenarios MVC y las mediciones por número de líneas y escritura preceden a las lecturas de cada clon. No se mezclan las pruebas de fallos, las de carga mixta ni las cifras del bloque 1.

### Seis lecturas por vuelta

Cada perfil tuvo un calentamiento de tres vueltas, luego tres rondas con tres sesiones de vendedor y 25 vueltas por sesión. Hay 75 muestras por ruta y ronda. Se comprobaron la sesión, el contenido y el orden de los primeros 20 resultados. Las cifras son p95 HTTP de k6 en ms, sin renderizado. Cada celda presenta las tres rondas en orden. [CSV con precisión de milésimas](evidencia/p95.csv) · [Recursos y contadores](evidencia/recursos.json).

| Ruta | Base antes | Base después | Compacto antes | Compacto después |
|---|---:|---:|---:|---:|
| Buscar clientes | 7,40 / 6,78 / 6,84 | 6,99 / 8,99 / 7,33 | 10,35 / 12,36 / 11,03 | 13,57 / 13,33 / 13,76 |
| Buscar productos | 6,71 / 6,80 / 7,23 | 8,85 / 10,40 / 8,07 | 17,31 / 17,37 / 14,82 | 20,29 / 20,46 / 20,78 |
| Nuevo pedido | 9,89 / 7,99 / 9,56 | 10,07 / 10,42 / 10,67 | 8,55 / 9,68 / 8,94 | 13,86 / 10,23 / 10,85 |
| Catálogo | 11,74 / 9,77 / 10,16 | 12,35 / 11,88 / 10,22 | 29,48 / 34,88 / 24,68 | 28,43 / 32,68 / 30,85 |
| Pedidos | 9,01 / 7,94 / 8,60 | 8,50 / 9,25 / 9,16 | 7,88 / 7,75 / 8,65 | 10,67 / 8,30 / 10,57 |
| Directorio | 11,09 / 9,51 / 8,15 | 10,88 / 10,26 / 10,46 | 9,35 / 9,46 / 10,68 | 13,92 / 10,09 / 11,93 |

En cada versión hubo 2.754 solicitudes y 2.718 comprobaciones, sin fallos HTTP ni de contenido. El tráfico recibido subió de 79.690.324 a 87.955.263 bytes, un 10,4 %. La muestra de captura de 20 productos creció de 2.293 a 12.933 bytes y la de clientes de 1.873 a 9.033. Incluyen ahora los comprobantes protegidos y, en productos, el inventario. [Captura previa](evidencia/antes-captura.json) · [Captura final](evidencia/despues-captura.json).

### Abrir un borrador y escribir

Se calentó cada formulario y se hicieron tres rondas de diez aperturas. Cada medición incluye la sesión HTTPS de Python sobre localhost y la lectura de la respuesta. Se usó rango más próximo, por lo que el p95 de diez coincide con el máximo. Los comandos incluyen los controles de acceso medidos en el servidor. La consulta adicional de existencias se mantiene constante. [Antes](evidencia/antes-lineas.json) · [Después](evidencia/despues-lineas.json).

| Líneas | Comandos EF antes → después | HTML en bytes | POST de alta en bytes | p95 antes, ms | p95 después, ms |
|---:|---:|---:|---:|---:|---:|
| 1 | 11 → 12 | 20.681 → 22.731 | 479 → 1.173 | 15,49 / 33,06 / 16,56 | 48,30 / 64,08 / 17,05 |
| 20 | 11 → 12 | 72.776 → 94.339 | 2.485 → 9.772 | 47,45 / 34,05 / 36,60 | 60,40 / 56,87 / 91,46 |
| 100 | 11 → 12 | 292.380 → 396.098 | 11.045 → 46.092 | 112,42 / 169,48 / 97,98 | 124,40 / 165,99 / 148,58 |

Para 100 líneas el formulario enviado crece en 35.047 bytes con estos nombres. El HTML incluye datos de selección, avisos y comprobantes. Los resultados de una red local no predicen el coste móvil en campo.

Después de una escritura de calentamiento se midieron tres rondas de diez pedidos de una unidad. Los tiempos locales incluyen la redirección al detalle. La decisión se midió desde la creación hasta la finalización del mensaje en SQL. [Escrituras previas](evidencia/antes-escrituras.json) · [Escrituras finales](evidencia/despues-escrituras.json).

| Operación | Meta local, ms | p95 antes, ms | p95 después, ms |
|---|---:|---:|---:|
| Guardar y ver detalle | < 1.000 | 87,34 / 86,86 / 174,63 | 110,02 / 48,99 / 69,97 |
| Encolar y ver detalle | < 1.500 | 63,21 / 90,18 / 159,01 | 82,75 / 55,68 / 87,94 |
| Hasta decisión con espera | Separada | 4.962 / 4.964 / 4.759 | 4.917 / 1.255 / 4.877 |

### Catálogo y escrituras equivalentes

Dos intentos de importar 2.468.512 bytes agotaron el límite original de 2 MiB, con `ConfigurationLimitExceeded` y la versión 24 intacta. El control compacto de 1.755.082 bytes pasó. Con el presupuesto de 4 MiB, la primera importación larga completa tardó 4,67 s internos y 6,25 s de proceso. La repetición equivalente tardó 1,60 s y 3,00 s. La reconciliación completa al abreviar nombres tardó 15,35 s internos, de ellos 13,09 s medidos en comandos SQL. Ese coste sigue presente cuando hay cambios reales. [Control](evidencia/antes-grande.json) · [Candidato](evidencia/despues-grande.json).

La sonda de transporte midió un pico de memoria del proceso de 265.551.872 bytes en la primera importación y 269.594.624 bytes en la recuperación tras rechazar 10.001 productos. Son medidas de la fase 1A. La sonda se retiró de la ruta normal. En el perfil compacto final los máximos muestreados por Docker durante las lecturas fueron 187,3 MiB de portal, 144,9 MiB de ERP y 1.808,4 MiB de SQL. [Sonda](evidencia/transporte.json).

| Muestra estable | Clientes / productos / inventarios actualizados por ciclo | Estado | Comandos EF | Mediana interna, ms | Mediana del proceso, ms |
|---|---|---:|---:|---:|---:|
| Base antes | 510 / 530 / 530 | 1 | 43 | 1.267,13 | 2.647,87 |
| Base después | 0 / 0 / 0 | 1 | 6 | 1.180,70 | 2.797,90 |
| Compacto antes | 5.000 / 10.000 / 10.000 | 1 | 601 | 2.728,43 | 4.235,89 |
| Compacto después | 0 / 0 / 0 | 1 | 6 | 1.481,55 | 2.765,09 |

Se contaron marcas posteriores al máximo previo de cada tabla y entidades guardadas por EF, en tres ciclos sin reservas cada uno. El tiempo interno abarca HTTP, validación y persistencia. El externo incluye el arranque de un proceso por ciclo. En el conjunto compacto la mediana interna bajó un 45,7 %. En la base el proceso completo incluso tardó más. El portal sigue leyendo y comparando el conjunto completo. No se midieron lecturas lógicas de SQL. [CSV por ciclo](evidencia/sync.csv).

## Regresión adicional con varios roles

En otro proyecto se sembraron 100 clientes, 100 productos y 500 pedidos históricos con semilla 2027. Cinco sesiones cubrieron dos vendedores, jefatura, operación y administración. Tras el calentamiento se ejecutaron tres rondas Baseline de 60 s. La serie anterior se interrumpió sin informe de la tercera ronda. Se excluyó completa y se repitió en una instalación nueva. [Serie completa y conciliación por ronda](evidencia/mixto.json).

| Indicador | Ronda 1 | Ronda 2 | Ronda 3 |
|---|---:|---:|---:|
| Solicitudes / comprobaciones | 1.897 / 2.897 | 1.897 / 2.897 | 1.897 / 2.897 |
| Pedidos nuevos confirmados | 30 | 30 | 30 |
| p95 buscar producto, ms | 8,85 | 8,16 | 8,26 |
| p95 detalle, ms | 10,23 | 9,60 | 9,66 |
| p95 alta / edición, ms | 21,23 / 19,21 | 27,52 / 26,23 | 23,03 / 20,06 |
| p95 encolado, ms | 21,77 | 22,28 | 15,39 |
| p95 espera hasta el primer intento, ms | 4.644 | 4.809 | 9.080 |
| p95 duración del intento, ms | 25 | 28 | 24 |
| p95 hasta decisión, ms | 4.660 | 4.837 | 9.092 |

Hubo cero fallos inesperados, cero reintentos y cero discrepancias de importes, reservas, mensajes o recibos. Quedaron 592 pedidos conciliados, incluidos los 500 históricos y dos del calentamiento. La mayor demora se observó antes de comenzar el intento. Los percentiles de componentes se calculan por separado. El desfase absoluto muestreado entre Windows y Docker alcanzó 4.509 ms en esta serie y 4.913 ms en las lecturas. No se restaron relojes de entornos distintos. El diagnóstico causal de la espera corresponde al bloque 3.

Se cumplieron las metas de p95 de 500 ms en búsquedas, 800 ms en listados y detalle, 1.000 ms al guardar y 1.500 ms al encolar, con menos del 1 % de fallos inesperados. La comparación controlada cubre lecturas y escrituras secuenciales. La serie mixta únicamente valida el candidato. Sigue pendiente probar la capacidad sostenida del candidato con 50 vendedores y 20.000 pedidos históricos.
