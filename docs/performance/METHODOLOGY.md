# Método de medición

## Diseño

La referencia es el código de la entrega fb7c9fd con los parches del [inventario](ENVIRONMENT.md), compilado en Release. Se mide HTTPS desde k6 junto al portal en la red interna. Cada usuario virtual mantiene su propio cookie jar, realiza un login de Identity y abre la página protegida. Reutiliza la sesión hasta el final de la ejecución. Las cookies se renuevan según las reglas del portal. Las cuentas representan roles, por lo que varios usuarios virtuales pueden compartir una identidad sintética. El perfil mide solicitudes MVC y JSON. El tiempo de representación visual y los recursos estáticos corresponden a otra clase de prueba. [Pruebas de carga en ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/test/load-tests?view=aspnetcore-10.0) · [Grafana k6](https://grafana.com/docs/k6/latest/)

| Tamaño | Clientes | Productos | Existencias | Históricos |
|---|---:|---:|---:|---:|
| Small | 100 | 100 | 100 | 500 |
| Medium | 1.000 | 2.000 | 2.000 | 5.000 |
| Large | 5.000 | 10.000 | 10.000 | 20.000 |

La semilla 2027 determina precios y distribución circular de clientes y productos. Los importes usan PEN, almacén 01 y cantidades de una a tres unidades. Los identificadores, fechas relativas y secretos se generan en cada instalación. El ERP se puebla primero. La sincronización real crea los registros locales. La historia usa una transacción entre las dos bases privadas, dos equipos, dos titulares, dos supervisores, un operador y un administrador. Cada histórico incluye una línea, tres estados, auditoría, mensaje Succeeded, intento, recibo Accepted y reserva. Los tiempos artificiales de estos intentos se excluyen con la frontera PublicNumber de cada corrida. Los límites de 10.000 registros por colección y 2 MiB por respuesta aplican también al perfil amplio.

En los laboratorios preparados al reanudar el trabajo, cada sincronización manual se acompaña de una lectura de la versión persistida y del tamaño que informa HttpContent tras el GET con búfer. Se conserva la validación de 2 MiB. La lectura de versión se hace fuera de la duración del servicio. El primer laboratorio es anterior a estas dos sondas. Se dejan vacías las columnas sin medición. Todos los laboratorios utilizan SQL con identificación de proyecto en la base privada del portal, dos bases de usuario esperadas y comprobaciones previas a la carga de las tablas.

## Ejecuciones comparables

Antes de cada perfil temporizado se ejecuta un SMOKE con hasta cinco sesiones. Los informes de calentamiento quedan separados. Repeat ejecuta las repeticiones sobre el mismo proceso y conserva los pedidos anteriores. Para una base idéntica hay que lanzar de nuevo el comando sin RunId. Los informes guardan la población antes y después de cada ensayo. La mezcla All alterna una captura completa por cada cuatro vueltas de cada vendedor, con búsquedas en todas las vueltas. Cada sesión espera un segundo entre iteraciones. Los lotes de Outbox solo ejecutan capturas completas y fijan el número de iteraciones.

El resumen k6 conserva media, mediana, p90, p95, p99, máximo y número de observaciones. Las operaciones temporizadas se registran tras comprobar su respuesta. Se utiliza http_req_duration en milisegundos, suma de envío, espera y recepción. Un POST exitoso se mide hasta la redirección al destino esperado. Los GET de revisión y el detalle tienen su propio coste. El contador operations incluye las operaciones medidas, excluye las peticiones auxiliares y se expresa también por minuto. La cantidad de pedidos se obtiene por separado. [Resumen personalizado de k6](https://grafana.com/docs/k6/latest/results-output/end-of-test/custom-summary/)

Objetivos estrictos de p95 en milisegundos para búsquedas 500, listados y detalle 800, crear o editar 1.000 y confirmar localmente 1.500. El objetivo de errores inesperados es inferior al 1 %. k6 devuelve 99 ante un incumplimiento. El ejecutor guarda el informe y devuelve error incluso cuando la conciliación tiene éxito. El parámetro FunctionalOnly sirve para el SMOKE manual de CI y conserva el veredicto de rendimiento dentro del JSON. Los 409 con validación MVC y la revalidación explícita del catálogo se cuentan aparte. Un conflicto sin esa evidencia, un login inesperado y una página incorrecta provocan un check fallido. [Umbrales de k6](https://grafana.com/docs/k6/latest/using-k6/thresholds/)

## Outbox y recuperación

| Medida | Definición |
|---|---|
| Generación | Duración del proceso k6 observada desde Python, con arranque de contenedor y sesiones. La duración interna del motor figura en k6.durationMs. |
| Adquisición | Primer IntegrationAttempts.StartedAtUtc menos OutboxMessages.CreatedAtUtc. La marca de adquisición se toma dentro de la transacción inicial. |
| HTTP al ERP | Duración de la actividad System.Net.Http.HttpRequestOut para POST al simulador, hasta recibir cabeceras. Los GET pueden incluir catálogo y consultas por referencia. |
| Intento | Suma por pedido de DurationMs persistido, que abarca trabajo de adquisición, comunicación y entrada a la finalización. |
| Total | CompletedAtUtc menos CreatedAtUtc por mensaje exitoso. Mide las marcas de negocio, con la finalización tomada dentro de la última transacción. |
| Ventana del lote | Desde el primer mensaje encolado hasta el último completado. Tasa = 60.000 × confirmados / ventana en ms. El vaciado residual comienza al encolar el último. La generación y el procesamiento pueden solaparse. |
| Cola | Se sondean pendientes, mayor antigüedad, Unknown, revisión, rechazo y éxito después de k6, cada dos o cinco segundos más el coste de muestreo. El máximo observado es una cota inferior del pico. |
| Reintentos | Intentos adicionales al primero, incluidos Lookup. La recuperación se mide desde la orden de arrancar el ERP hasta observar cero pendientes, incluido el intervalo de sondeo. |

La interrupción detiene únicamente el ERP etiquetado del laboratorio y lo reactiva en finally tras observar Unknown. La prueba de Chromium complementa el caso con la pérdida de respuesta tras la aceptación. Se exige igualdad entre altas observadas y persistidas, envíos y confirmaciones, y entre mensajes y recibos. La consulta compara clave, referencia, resultado, payload y hash. Comprueba subtotal, importes de línea y saldo reservado acumulado por SKU frente a las líneas confirmadas. Las restricciones únicas y los reenvíos de la suite de captura cubren la idempotencia. Una diferencia invalida la prueba. La conciliación de reservas mide el saldo neto por producto.

El tiempo de generación incluye el sondeo del anfitrión si este termina después de que k6 haya salido. Por ello puede superar ampliamente la duración interna en un lote corto. En esta máquina también se observó el caso inverso. Los [saltos de reloj](BOTTLENECKS.md) impiden intercambiar ambos cronómetros. Las ventanas de procesamiento proceden de las marcas persistidas por la aplicación y el motor. Las tasas por minuto de esas ventanas no se extrapolan a capacidad de producción.

## SQL y recursos

La copia temporal incorpora [PerfProbe](../../performance/Probe.cs) mediante puntos exactos que fallan si cambia el código anfitrión. El middleware cuenta los eventos EF de cada solicitud antes de Identity. La medición de sincronización rodea el servicio completo. Se registran comandos ejecutados, suma de su duración, entidades que entran al seguimiento, entidades escritas por SaveChanges y tiempo de transacciones explícitas entre inicio y commit. El seguimiento incluye altas. Un comando puede agrupar varias sentencias. La duración de comando de lectura excluye parte del consumo del lector. Los percentiles de estas sondas y de SQL usan rango más próximo, mientras k6 interpola. [Consultas eficientes en EF Core](https://learn.microsoft.com/en-us/ef/core/performance/efficient-querying)

Las DMV aportan instantáneas de esperas por bloqueo, índices, memoria y estadísticas de la caché de planes. Se agregan por hash y base, con clasificación orientativa por texto y prioridad para las búsquedas etiquetadas. Se exportan hasta 30 filas por captura, omitiendo texto SQL, argumentos y sesiones. [Consultas](queries.csv) conserva las tres de mayor incremento de tiempo acumulado y las búsquedas etiquetadas por corrida. Solo compara la misma base, hash y categoría presentes en ambas capturas con incremento de llamadas y sin diferencias negativas. Un cambio de plan o expulsión de caché limita la comparación. Los valores en microsegundos son totales acumulados. Las esperas incluyen todo el SQL privado.

Los CSV se relacionan por `utc` con [runs.csv](runs.csv). Filtrar por `label=test` para separar las mediciones de `warmup`. La clave de [catalog.csv](catalog.csv) es proyecto e iteración. El campo `functional` falta en los cuatro primeros informes originales. El consolidado deja esas celdas vacías y mantiene los indicadores de aprobación y conciliación que sí registraron. Una muestra ausente de recursos o desfase tampoco equivale a cero.

Docker stats muestrea CPU y memoria del portal, ERP y SQL. El 100 % representa aproximadamente un procesador lógico. Un SMOKE de menos de un segundo puede terminar antes de la primera muestra. El consumo de contenedor es la referencia de memoria porque el contador de proceso del motor puede incluir memoria distinta de la contabilizada por cgroups. Las muestras posteriores añaden el desfase del reloj invitado contra el punto medio de una consulta al reloj del host y la mitad del viaje como incertidumbre. Se preservan los valores observados.

Los límites del laboratorio son 3 GiB para SQL con 2.048 MiB configurados en el motor, 1 GiB para el portal, 768 MiB para ERP y otros 768 MiB para k6. Se corta la carga si un servicio muestreado alcanza el 93 % de su límite, si los errores llegan al 10 % tras el margen inicial de diez segundos o si se excede el tiempo del perfil más 90 segundos. Cada petición admite 12 segundos. El plazo de drenaje es 90 segundos más 1,2 por mensaje. Una ejecución solicitada admite hasta 3.600 segundos, 100 VU, 1.000 pedidos por lote y cinco repeticiones. Para detener de forma manual se puede interrumpir la consola. En un proyecto conservado se debe esperar la conciliación antes de repetir.
