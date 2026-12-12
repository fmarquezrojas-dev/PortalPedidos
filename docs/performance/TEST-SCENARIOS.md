# Escenarios y criterios de aceptación

La [configuración k6](../../performance/k6/config.js) establece los ejecutores y umbrales. El host está fijado dentro de la red de prueba. El primer GET proporciona el token del formulario. La sesión requiere la redirección exacta al inicio y acceso a la vista protegida. Las lecturas fallan ante redirecciones, errores o marcadores ausentes. Un 200 de un formulario devuelto con errores tampoco equivale a guardar.

| Operación | Ruta o evidencia | Validación principal | Selección |
|---|---|---|---|
| Inicio de sesión | GET y POST /Account/Login, GET / | Cookies de sesión y Mi espacio comercial | Cada VU |
| Dashboard | /Dashboard | Panorama comercial | Dashboard |
| Directorio | /Customers | Código PC de la semilla | Customers |
| Búsqueda de clientes | /Orders/SearchCustomers | Prefijo PC, 20 códigos, identificadores y hasMore | Search |
| Búsqueda de productos | /Orders/SearchProducts | Prefijo PP, mismas comprobaciones y precio usado en captura | Search |
| Inventario | /Catalog | Producto PP en el listado con disponibilidad del almacén 01 | Inventory |
| Listado de pedidos | /Orders | Enlace a un pedido visible | Orders |
| Detalle | /Orders/Details/{id} | Historial de estados | Orders |
| Crear borrador | GET y POST /Orders/Create | DraftId nuevo, cliente y una unidad, redirección al mismo pedido | Create |
| Editar borrador | GET y POST /Orders/Edit/{id} | Producto recuperado, RowVersion, dos unidades y aceptación de precios | Edit |
| Confirmar localmente | GET y POST /Orders/Submit/{id} | Versión renovada, confirmación explícita y detalle | Submit |
| Integrar en ERP | Trabajador real y recibo SQL | Succeeded, Accepted, identidad, importe, reserva y tiempo HTTP del cliente | Outbox |
| Consultar integración | /Integration y /Integration/Details/{id} | Enlace real de mensaje e historial de seguimiento | Integration |
| Atención | /Integration/Attention | Contador de operaciones abiertas | Attention |
| Auditoría | /Audit | Enlace de evento, con permiso de administrador | Audit |

Los pares de búsquedas alternan offset 0, 20 y 40. Cada captura toma identificadores del JSON. Se usa el día siguiente a la fecha ofrecida por el servidor para tolerar el cambio de día local. Edit y Submit incluyen los pasos de escritura previos. La métrica de login mide el POST y la de integración en el portal mide su detalle. La comunicación con el simulador se registra por separado. La búsqueda del monitor puede abrir un pedido distinto del recién enviado. La conciliación SQL cubre todos los del lote.

En All los cuatro primeros usuarios son vendedor, supervisor, operador y administrador. El quinto es el otro vendedor. A partir de ocho VU la proporción por grupo de ocho es 4 vendedores, 2 supervisores, 1 operador y 1 administrador. Todos consultan pedidos y panel. Vendedores capturan y consultan existencias. Los supervisores ven sus equipos. Operación consulta monitor y atención. Administración consulta auditoría. El perfil de cartera es abierto. La suite Test-Capture -Portfolio comprueba la cartera restringida en otra instalación.

| Perfil | Valor por defecto | Interpretación |
|---|---|---|
| Smoke | 4 VU, una vuelta por VU, límite 60 s | Cobertura funcional. Outbox utiliza iteraciones compartidas y un objetivo exacto de pedidos. |
| Baseline | 5 VU, 60 s | Carga baja constante tras calentamiento. |
| Load | 50 VU de techo, 120 s | Escalones de 5, 10, 25 y 50 con transición de un segundo y resto de meseta. |
| Stress | 100 VU de techo, 180 s | Añade escalones de 75 y 100. Solo para laboratorio con recursos suficientes. |
| Spike | 4 → 25 → 4, 90 s | Compara los tercios inicial, pico y recuperación. |
| Soak | 5 VU, 600 s | Compara los tres tercios de la prueba y la serie de recursos. |

Users fija el máximo en las rampas. Las mesetas se reparten el tiempo solicitado. El margen al finalizar es de hasta 15 segundos. El resumen de tercios de Spike y Soak mezcla las operaciones medidas salvo el login, por lo que depende de la composición de carga. Un ensayo breve de Soak solo valida el mecanismo de observación. [Método y límites](METHODOLOGY.md)
