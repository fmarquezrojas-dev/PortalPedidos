# Diagnóstico de rendimiento

La prioridad combina el impacto en un pedido, la frecuencia y la solidez de la evidencia. Las mediciones corresponden a un solo equipo. [Resultados](BASELINE.md) · [Método](METHODOLOGY.md)

## 1. Espera de integración bajo ráfagas · impacto alto

**Confirmado.** El [trabajador](../../src/Portal.Web/BackgroundServices/OrderOutboxWorker.cs) toma hasta diez mensajes secuenciales y después espera cinco segundos. Cada uno abre un ámbito. El [procesador](../../src/Portal.Infrastructure/Integration/OrderOutboxProcessor.cs) adquiere y finaliza con transacciones separadas y bloqueo exclusivo de aplicación, usa una concesión de 120 s y llama al simulador fuera de ellas. El [ERP](../../src/ErpSimulator.Api/Services/Orders/ErpOrderService.cs) valida identidad y reserva con recibo dentro de su propia transacción.

En régimen sostenido, sin contar el coste de procesar los mensajes, las pausas limitan a un trabajador a unos 120 mensajes/min. Se midieron 104,98 y 105,07 en 500 y 1.000. Al duplicar la carga, el p95 total pasó de 261,613 s a 514,316 s. El POST al ERP siguió cerca de 12 ms en p95. Incluso la carga mixta de 50 usuarios dejó 82 pendientes pese a cumplir el objetivo de confirmación local.

En SQL se ordenaron los mil intentos por inicio e identificador, todos exitosos en el primer intento. Al agruparlos de diez en diez, la mediana entre el primer inicio y el último fin del grupo fue de 227 ms. Las 99 separaciones entre grupos tuvieron mediana de 5.008 ms y sumaron 538,062 s, el **94,2 %** de la ventana de 571,075 s. El archivo local `artifacts/b1-local/batch1000-cycles.json` permite comprobar el cálculo. Los grupos se infieren por orden y tamaño, sin instrumentar el bucle. Los saltos de reloj afectan especialmente a los extremos.

**Conclusión operativa.** Presentar por separado la aceptación local y el tiempo hasta que el ERP confirma. Las pruebas identifican la espera anterior al primer intento como el coste dominante. No aíslan el coste individual de cada bloqueo ni demuestran que quitarlo sea seguro. En el bloque dedicado al Outbox se debería contrastar cualquier cambio con los cinco lotes y ambas modalidades de fallo, conservando idempotencia, orden, recuperación y saldo reservado. [Nivelación mediante colas](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling) · [Consumidores competidores](https://learn.microsoft.com/en-us/azure/architecture/patterns/competing-consumers)

## 2. Reescritura del catálogo y contención con la captura

El [trabajador](../../src/Portal.Web/BackgroundServices/CatalogSyncWorker.cs) comienza al arrancar y usa un temporizador de 60 segundos. El [servicio](../../src/Portal.Infrastructure/Synchronization/CatalogSyncService.cs) descarga todo antes de abrir su transacción, permite versiones iguales con observaciones recientes, carga tres colecciones completas y asigna fechas nuevas. El ERP también materializa las tres listas en una lectura Serializable. Se vuelven a guardar las filas aunque no haya cambios comerciales.

**Omisión comprobada.** En la generación del lote de 1.000, a las 05:34:56 UTC, el GET fue seguido de un fallo al solicitar el bloqueo exclusivo `PortalPedidos.CatalogSync` con espera cero. El trabajador registró la omisión. La sonda midió 18,824 ms y cero escrituras. Las ocho sincronizaciones siguientes sí escribieron 301 entidades cada una y promediaron 123,46 ms. La media de los nueve intentos es diferente. La evidencia local está en `artifacts/b1-local/batch1000-sync.log`.

El [servicio de borradores](../../src/Portal.Infrastructure/Services/Orders/OrderDraftService.cs) usa el mismo recurso en modo compartido. La coincidencia con la captura hace probable la competencia entre lectores y escritor. El log no identifica la sesión tenedora del bloqueo. No se registró un pedido perdido ni un conflicto de negocio en ese lote. Para comparar en el Bloque 2, separar inserción inicial, repetición con versión igual y cambios reales. Incluir la vigencia de la observación, productos desactivados, existencias, conflictos y lecturas concurrentes en las pruebas de regresión.

## 3. Conteo de pedidos del supervisor · coste creciente

En Baseline 1 las dos búsquedas consumieron seis comandos EF por petición, los listados de pedidos siete y el detalle once. Los POST de creación, edición y envío usaron 16, 17 y 16 comandos de media. Sus transacciones promediaron 10,19, 11,75 y 8,85 ms. Las sondas incluyen autenticación. No hay evidencia suficiente para atribuir los comandos repetidos a un N+1. [Desglose por ruta](ef.csv)

Query Store en Small permitió identificar el hash `0x0BD3D6D82AD1D611`. Agrupa los pedidos por estado y cuenta los propios o los de equipos activos supervisados por el usuario. [DashboardQuery](../../src/Portal.Infrastructure/Queries/DashboardQuery.cs) y [OrderQuery](../../src/Portal.Infrastructure/Queries/Orders/OrderQuery.cs) aplican esa [regla de visibilidad](../../src/Portal.Infrastructure/Queries/Security/OrderVisibility.cs). Las DMV no separan qué controlador ejecutó cada llamada. Los planes 21 y 104 de Small muestran un recorrido del índice agrupado PK_SalesOrders, Nested Loops y búsqueda por PK_SalesTeams. Se conservaron únicamente operadores y objetos en `artifacts/b1-local/small-plan-operators.json`. No se presupone que Large eligiera el mismo plan.

| Baseline | Ejecuciones del hash | Lecturas lógicas | Lecturas por ejecución | Tiempo SQL acumulado |
|---|---:|---:|---:|---:|
| Small 1 | 118 | 126.844 | 1.075 | 84,29 ms |
| Small 2 | 118 | 134.879 | 1.143 | 93,29 ms |
| Medium | 116 | 1.194.914 | 10.301 | 688,51 ms |
| Large | 110 | 4.516.203 | 41.056 | 2.569,40 ms |

Entre Small 1 y Large el número de históricos creció 40 veces y las lecturas por ejecución unas 38 veces. En Large este hash acumuló el mayor tiempo entre las entradas comparables de la muestra. El p95 del listado subió de 10,52 a 45,74 ms y el del panel de 11,79 a 55,91 ms. Estos cambios justifican separar el coste por rol en futuras mediciones. No permiten atribuir toda la latencia de esas páginas al conteo.

En Stress Search sobre Small, cada búsqueda etiquetada ejecutó 2.617 llamadas y 10.468 lecturas lógicas, cuatro por llamada. Otro hash de Identity se ejecutó 5.334 veces. En Baseline Large las búsquedas de productos y clientes registraron respectivamente 293,5 y 184,3 lecturas por ejecución. El prefijo coincide con todos los códigos de la semilla. La selectividad real de una búsqueda comercial puede ser distinta. [Diferencias por hash](queries.csv)

Durante Load hubo 4.665 búsquedas, 4.511 escaneos y 590 accesos por clave en PK_SalesOrders. El índice de propietario y fecha tuvo 590 búsquedas. Hubo 720 escaneos en PK_AuditEvents. Las esperas por bloqueos sumaron 73 ms en tres eventos. Estos conteos incluyen operaciones en segundo plano. La sola presencia de escaneos en tablas pequeñas no justifica crear índices. Se requiere comparar planes reales, filas y lecturas por rol y tamaño antes de atribuir el coste a una ruta o a un índice concreto.

En Medium y Large se acumularon 861 y 611 ms de esperas por bloqueo. La apertura del formulario GET Orders/Create alcanzó máximos de 432 y 313 ms en el servidor. La transacción de sincronización periódica duró 660 y 1.583 ms. Hay recursos compartidos entre estas operaciones, pero sin trazas de sesiones bloqueadas no se puede demostrar que esos máximos se debieran al catálogo.

## Riesgo de reloj con impacto funcional · prioridad alta

La restricción [CK_IntegrationAttempts_FinishedAt](../../src/Portal.Infrastructure/Persistence/Configurations/IntegrationAttemptConfiguration.cs) exige que el fin de un intento sea nulo o igual o posterior a su inicio. El procesador consulta `SYSUTCDATETIME()` al adquirir y lo vuelve a consultar en la transacción de cierre. En la captura `bba5dbecbd89` del pedido 1004 se observó la siguiente secuencia, en UTC del 12 de diciembre.

| Hora | Evidencia |
|---|---|
| 05:50:11,895 | El borrador pide para el 13 de diciembre. La confirmación local se registra a las 05:50:34,686. |
| 05:50:36,236 | El Submit termina con ERP_CONNECTION_FAILED tras la pérdida simulada de respuesta. |
| 05:50:46,258 | Inicio del primer Lookup en SQL. Concesión hasta 05:52:46,258. |
| 05:50:44,887 según Docker | La transacción de cierre falla en FinishAsync con SQL 547 por la restricción temporal. El valor rechazado no se persistió. |
| 05:51:57,707 según SQL | Consulta de control con el intento aún iniciado, el mensaje en Processing y el pedido en Queued. El navegador agota su ventana de 100 s y la suite detiene los servicios. |
| 05:53:09,753 | Tras reanudar únicamente esta captura, el trabajador recupera la concesión vencida, marca el intento INTERRUPTED y vuelve a consultar la referencia. |
| 05:53:10,089 | ORDER_ACCEPTED. Un mensaje Succeeded, un recibo Accepted correspondiente a la referencia final y siete unidades reservadas para siete confirmadas. |

**Alcance de la prueba.** Se ha demostrado una inversión de tiempos entre lecturas del motor que impidió confirmar el primer Lookup. La marca de Docker es la de emisión del error, no el dato rechazado por SQL. La recuperación incluyó el tiempo con los servicios detenidos, por lo que no representa una latencia normal de reintento. Se preservan `capture-clock.log`, `capture-lease.txt`, `capture-recovered.txt` y `capture-resume.log` en `artifacts/b1-local/`. No se amplió el plazo, se alteró la restricción ni se reparó el mensaje manualmente.

El retroceso del reloj sí tiene consecuencias funcionales en esta instalación. No se conoce el mecanismo exacto que lo provocó. Antes de evaluar cambios de integración conviene comprobar la estabilidad de Windows, la VM y SQL en paralelo y diseñar una regresión con tiempo controlado para pérdida de respuesta y recuperación de concesión. Conservar la comprobación de integridad temporal.

## Incidencia de medición que condiciona la lectura de los tiempos

**Se mantiene el incumplimiento de edición.** La caída de 05:08:41 UTC dejó diez ediciones, mediana de 15,42 ms, máximo de 4.175,84 ms y p95 de 2.304,29 ms frente a 1.000 ms. El percentil interpolado de diez observaciones da un peso de 55 % al máximo. k6 devolvió 99. En la repetición de las 05:14:37 fueron 15,00, 18,97 y 18,92 ms respectivamente, con salida 0. Ninguna de las dos registró pérdidas, conflictos o errores inesperados. [Tiempos individuales por operación y corrida](scenarios.csv) · [Códigos y relojes](runs.csv)

| Evidencia del primer incidente | Interpretación |
|---|---|
| El cronómetro monotónico del anfitrión registró **949 ms** para lanzar Docker, ejecutar k6 y salir. k6 registró **4.507,57 ms** internos. | La petición de 4.175,84 ms ni siquiera cabe en toda la ventana del anfitrión. Las dos medidas no pueden interpretarse como la misma escala de tiempo transcurrido. |
| En el portal, diez POST Orders/Edit tuvieron una media de 14,20 ms y un máximo de 16,27 ms. La espera acumulada por bloqueos SQL en toda la prueba fue 0 ms. | No hay evidencia de una edición de cuatro segundos dentro del middleware medido. La sonda excluye partes del transporte y la espera previa al middleware. |
| En la salida con marcas de Docker se pasa de 05:08:44,722 a 05:08:48,886 UTC entre un GET de revisión y un POST de edición. Los pedidos 2224–2227 también cruzan ese intervalo entre creación y envío. | La discontinuidad alcanza las marcas del invitado. En las dos líneas base hubo máximos de 4.164 y 4.164 ms en otras rutas, auditoría y detalle. |
| Las primeras 25 comparaciones entre Windows e invitado dieron desfases de +1,500 a +4,137 s, con semiviaje máximo de 62 ms. Al reanudar se midieron otros 65 pares, de +1,505 a +4,225 s, con semiviaje máximo de 132 ms. | En la segunda serie hubo tres incrementos del desfase de 2,630, 2,670 y 2,645 s. En el primero transcurrieron 1,102 s del cronómetro de Windows, 1,00 s de uptime en Linux y 3,731 s del reloj de pared de Linux. |

**Diagnóstico.** Está demostrada la inestabilidad de la referencia temporal. Un salto del reloj del invitado es una explicación probable del máximo. No se muestrearon los relojes simultáneamente con aquel POST ni se conservaron trazas por solicitud del generador. No se puede atribuir el tiempo exacto a una causa de virtualización, red o aplicación. Los desfases absolutos constantes se cancelan al restar dos instantes en la misma máquina. Los cambios durante la ventana sí pueden alterar intervalos, tasas y percentiles.

Los archivos locales `artifacts/b1-local/time.json`, `clock-resume.json` y `outage-probes.json` conservan las muestras y las sondas filtradas. Para contrastar los relojes se tomó la hora UTC de Windows antes y después de consultar `date +%s.%N` y `/proc/uptime` dentro del SQL privado, junto a `time.monotonic()` del anfitrión. El desfase usa el punto medio y la incertidumbre indicada es la mitad del tiempo de ida y vuelta. No se tocaron relojes ni se restaron valores de los informes.

En una comparación futura conviene verificar primero la estabilidad de la VM, tomar marcas monotónicas y de pared simultáneas y correlacionar solicitudes del cliente y servidor. Conservar siempre la prueba con salida 99 al lado de sus repeticiones.
