# Contratos y decisiones técnicas

## Mantenimiento e identidad

La intervención previa resolvió las dos alertas de referencia según las versiones corregidas en [GHSA-47j5-f64q-w7xc](https://github.com/advisories/GHSA-47j5-f64q-w7xc) y [GHSA-fq9x-gv3c-8fxr](https://github.com/advisories/GHSA-fq9x-gv3c-8fxr). No se atribuye exposición histórica al portal a partir de metadatos NuGet. Se mantuvieron el sello de seguridad comprobado en cada petición, autorización por políticas y el cierre de sesión con antiforgery. El cargo profesional carece de efecto sobre los permisos. No se actualizó Windows.

## Una lectura completa en memoria acotada

El diagnóstico de la copia instrumentada identificó HttpRequestException con ConfigurationLimitExceeded en GetAsync. La traducción genérica ocultaba el motivo. El presupuesto predeterminado de 4.194.304 bytes deja cerca de 70 % de margen sobre la prueba de 2.468.512 bytes. Erp:CatalogMaxBytes admite entre 1 y 16.777.216. El extremo superior es un guardarraíl configurable en el código, sin pruebas de capacidad a ese tamaño. El máximo funcional continúa siendo 10.000 por colección. Ambos límites se aplican a la vez. El máximo de registros no garantiza que todos los textos quepan.

[HttpCompletionOption](https://learn.microsoft.com/en-us/dotnet/api/system.net.http.httpcompletionoption?view=net-10.0) exige atender el cuerpo después de las cabeceras. El plazo enlazado de 30 segundos incluye esa lectura. CatalogReadStream entrega al deserializador como máximo el presupuesto y detecta el primer byte sobrante. Rechaza una longitud declarada excesiva y comprueba el final real aun sin cabecera. Se conserva un grafo DTO y los búferes del lector. La memoria del proceso incluye también EF, SQL Client y runtime. El máximo observado es una medida del proceso de sincronización en el instante de la sonda.

| Señal | Interpretación |
|---|---|
| ERP_CATALOG_TOO_LARGE | Límite y mínimo observado o declarado en bytes |
| ERP_TRUNCATED_RESPONSE | Transporte cerrado prematuramente o longitud inconsistente |
| ERP_INVALID_RESPONSE, CATALOG_INVALID | JSON inválido, incompleto o contrario a reglas del dominio |
| ERP_TIMEOUT, ERP_CONNECTION_FAILED, ERP_UNAVAILABLE | Plazo, conexión o fallo del servidor respectivamente |
| Cancelación externa | Se propaga al llamador sin registrar un fallo empresarial |

Se registra el último éxito UTC en el diagnóstico de sincronización. El worker conserva LastErrorCode con la protección frente a éxitos posteriores. No se incluyen cuerpos, cabeceras privadas ni claves. Se mantiene la instantánea completa del simulador, leída en aislamiento Serializable. Si en el futuro fuera preciso fraccionarla, cada página debería acreditar una versión y un conjunto completos, con validación conjunta antes del cambio atómico de versión.

## Ventas e inventario

Las búsquedas recuperan una página de 20 y una fila centinela para saber si quedan resultados. Solo se consulta el stock 01 de los 20 mostrados. El formulario relee en lote los identificadores elegidos en apertura, edición y respuestas con errores. La confirmación usa las líneas del borrador y los datos de catálogo recuperados con permiso. Se conservaron la ordenación, el filtro de cartera, las respuestas tardías descartadas por generación, los reintentos y la selección nativa con teclado. Véase [proyecciones y consultas eficientes de EF Core](https://learn.microsoft.com/es-es/ef/core/performance/efficient-querying).

StockReading valida versión de producto e inventario, almacén, último éxito y observación. Son válidos los límites exactos de cinco minutos antes y un minuto después del reloj UTC. El entero vendible es el suelo de Available. Un registro ausente, otro vencido o de otra versión y una existencia real de cero tienen significados distintos. Una caída se indica junto a la última lectura conocida mientras siga vigente. La página informa en hora de Lima. La edición sin red mantiene el formulario abierto cuando el navegador detecta desconexión. No hay guardado fuera de línea.

Cada cantidad se valida entre 1 y 9.999, máximo 100 productos diferentes. La acumulación interactiva de duplicados respeta el tope. El servidor rechaza duplicados manuales. El importe es el redondeo por línea a centésimos de PEN, mitad hacia arriba para importes positivos. El navegador usa diezmilésimas enteras y BigInt. La revisión muestra la diferencia de importes redondeados. El borrador admite faltantes. El encolado vuelve a validar bajo bloqueo y transacción y nunca reserva. La decisión final pertenece al ERP.

## Selección verificable y ediciones

La [protección con vigencia limitada de ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/security/data-protection/consumer-apis/limited-lifetime-payloads?view=aspnetcore-10.0) usa el anillo existente y el propósito PortalPedidos.CommercialSelection.v1 con ámbito del usuario. Dos horas permiten preparar una propuesta extensa y acotan la reutilización de un formulario abandonado. Un comprobante incluye identificador, código, nombre, versión, unidad y precio cuando corresponde, y la exigencia de nueva aceptación. Solo se emiten para clientes elegibles y productos activos. El stock cambia independientemente y queda fuera. Para 100 líneas se verifican hasta 101 comprobantes en memoria. El tamaño medido figura en RENDIMIENTO-ANTES-DESPUES.

El servidor relee las entidades dentro de la transacción y comprueba cada vínculo, el intervalo entre versión de formulario y versión actual, acceso y disponibilidad comercial. Una prueba ausente, caducada o incoherente exige revisar. Se recargan las opciones sin confiar en precios ocultos. Si el cambio es ajeno y los valores siguen iguales, se graba directamente la versión vigente. DraftId conserva la idempotencia. [RowVersion sigue detectando conflictos de edición](https://learn.microsoft.com/es-es/ef/core/saving/concurrency). La confirmación final compara también el nombre del cliente, descripción, unidad y precio guardados. La copia de un rechazo mantiene la verificación estricta de versión, la vista previa, la aceptación y ReplacesOrderId. Un cambio ajeno durante la copia requiere recargar la vista previa.

## Marcas temporales e integridad

| Dato | Escritura y lectura |
|---|---|
| Customers y Products.UpdatedAtUtc | CatalogSyncService fija la hora de la materialización completa. Directorio y catálogo mantienen sus datos comerciales. Una lectura equivalente no altera estas marcas. No acreditan por sí solas la última modificación comercial individual. |
| InventorySnapshots.ObservedAtUtc | Hora física común del último inventario materializado. StockReading y ProductCatalogQuery verifican pertenencia antes de aplicar la observación global. |
| CatalogSyncStates.InventoryAnchorUtc | Vínculo entre filas físicas y la lectura completa. Nunca habilita un registro ausente. |
| CatalogSyncStates.LastObservedAtUtc | Observación más reciente en el origen. Se rechaza el retroceso, incluso si avanzó la versión general. |
| LastSuccessAtUtc | Hora local de completado registrada en la transacción. Directorio, catálogo, panel, copia y pedidos siguen usando el estado de sincronización. |
| CatalogVersion | Ordena fotos y certifica pertenencia al conjunto. El simulador incrementa también al reservar. La copia de rechazo y el envío comprueban versiones. |

La optimización exige igualdad determinista de códigos, pertenencia, actividad, nombres, unidades, precios, cantidades por artículo, almacén y marcas de inventario para la misma versión. Se conservan los históricos inactivos. Un arranque sin marca, una copia incompleta, una versión nueva o diferencias reales llevan a reconciliación completa. La validación, sp_getapplock, rechazo de retrocesos y commit permanecen. LastObservedAtUtc solo avanza tras validar el conjunto, con nueva comprobación de vigencia antes del commit. El camino equivalente cuesta una lectura completa y seguimiento EF. Se evitó la escritura masiva, queda el coste de lectura. No se programó sincronización incremental.

## Actualización y reversión

RecordReviewedUnit añade SalesOrderLines.UnitCode nullable. Los borradores anteriores se abren y requieren revisión para registrar la unidad antes de encolar. VerifyFullCatalogRead añade dos datetime2(3) nullable en CatalogSyncStates. El primer ciclo posterior reconcilia todo. No hay migración ERP. Las pruebas actualizaron un clon con datos y crearon otro desde cero.

Para regresar a la reconciliación en cada lectura, configurar CatalogSync:AlwaysReconcile en true en la instancia de prueba y comprobar una sincronización completa antes de usar lectores anteriores. Conservar las columnas y los datos recogidos. Una reversión de binarios exige coordinar cliente y servidor y vaciar formularios abiertos. Los Down eliminan información, por lo que requieren respaldo y autorización fuera de este trabajo. No se ejecutaron contra bases habituales.
