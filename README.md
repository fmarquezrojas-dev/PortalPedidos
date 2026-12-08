# PortalPedidos

Vendedores, supervisores y operadores usan PortalPedidos para saber quién atiende a cada cliente y si su pedido llegó al ERP, incluso cuando se interrumpe la conexión. El vendedor prepara un borrador con productos del catálogo. Al confirmar el envío, el portal marca el pedido como pendiente y guarda su mensaje de salida (Outbox) en la misma transacción. El **ERP simulado** recibe el pedido, reserva existencias si lo acepta o registra el motivo del rechazo. El vendedor ve el resultado en el detalle, el supervisor consulta los pedidos de su equipo y el operador atiende los envíos pendientes.

**Pedido #1004 · PEN 86,42 (prueba de noviembre).** El simulador aceptó siete unidades de TP0400 y la respuesta se perdió antes de llegar al portal. Mientras el operador veía **Resultado ERP por confirmar**, el portal consultó la referencia original. El pedido terminó **Confirmado**, con un solo recibo y siete unidades reservadas. [Seguir el pedido #1004](docker/VALIDATION.md#respuesta-perdida-después-de-la-aceptación) · [Ver qué ocurre cuando vence una suplencia](docker/VALIDATION.md#cartera-comercial-y-suplencias)

## Instalación

Para evaluar la entrega antes de su fusión, clona el repositorio y ejecuta `git switch entrega/captura-atencion-cartera`. El PR identifica el commit y sus controles. [PR de publicación](https://github.com/fmarquezrojas-dev/PortalPedidos/pull/1)

Desde la raíz del repositorio, elige el lanzador de la instalación que quieres abrir.

| Instalación | Comando de PowerShell | Acceso | Datos |
| --- | --- | --- | --- |
| Windows con .NET y SQL Server, después de preparar esquema y cuentas | `.\IniciarPortal.cmd` | `https://localhost:7271/Account/Login` | `PortalDb` y `ErpSimulatorDb` en SQL Server de Windows. El simulador atiende en 7117. |
| Docker Desktop con contenedores Linux | `.\AbrirPortalDocker.cmd` | `https://localhost:8271/Account/Login` por defecto | `PortalPedidosDockerDemo` y `ErpSimulatorDockerDemo` en el volumen de Compose. |

Cada instalación guarda sus cuentas, contraseñas, equipos y pedidos. En Windows eliges las contraseñas de las cuentas iniciales al ejecutar la semilla. En Docker, el inicializador genera la contraseña en `.docker-local/seed-password`. Una instalación nueva puede mostrar cero equipos. El administrador ve el directorio completo en **Equipos → Todos** con la búsqueda vacía. [Preparar Windows y Visual Studio](docs/VISUAL-STUDIO.md) · [Preparar Docker](docker/README.md)

En Windows con Docker Desktop en modo Linux x64, haz doble clic en **AbrirPortalDocker.cmd** cada día. El archivo inicia Docker Desktop si hace falta y abre el acceso en el puerto de esta copia. En una instalación nueva te pide confirmación para ejecutar `docker\Initialize-Demo.ps1`. También puedes crear un acceso directo a ese archivo y llamarlo **Abrir PortalPedidos**.

El inicializador construye las aplicaciones .NET 10, prepara SQL Server Developer, aplica las migraciones y carga el catálogo y tres cuentas de demostración. Con los tres servicios saludables, configura la confianza del navegador en el certificado público de esa instalación y abre `https://localhost:8271/Account/Login`. [Certificado y navegador](docker/README.md#certificados-y-navegador) · [Instalación con SQL Server y Visual Studio](docs/VISUAL-STUDIO.md)

**Recorrido en una instalación recién preparada**

1. Entra como `vendedor@portal.test` y abre **Nuevo pedido**. Busca y selecciona `C001` (Ferretería Central) y `P001` (Cemento Portland 42.5 kg). Con una unidad, **Guardar borrador** abre el detalle con el importe **PEN 32.00**.
2. Anota el número de pedido. Pulsa **Revisar y enviar**, marca la casilla de confirmación y pulsa **Confirmar envío**. Actualiza el detalle hasta ver **Confirmado**. En **Historial de estados** puedes seguir el paso de **Borrador** a **Pendiente de integración** y el resultado del ERP.
3. Cierra la sesión del vendedor, entra como `operador@portal.test` y abre **Integraciones**. **Atención operativa** muestra las operaciones abiertas. Para localizar un pedido ya confirmado por su número, abre **Monitor completo e historial** y consulta sus intentos.

## Funcionalidades

### Cargos, acceso y cese

**Roles y permisos → Cargos y áreas** permite consultar los trece cargos del catálogo. En **Usuarios → Administrar usuario** aparecen el área, los cargos vigentes, los equipos y los roles efectivos. Cambiar el cargo conserva los permisos de Identity. **Finalizar asignación** cierra el cargo elegido. **Registrar cese** retira el acceso, cierra las relaciones comerciales y revoca la sesión en la siguiente petición. Los pedidos y el historial siguen disponibles para las cuentas autorizadas. [Perfil e historial laboral](docs/DISENO-PORTAL.md#perfil-profesional-en-usuarios)

### Captura de pedidos

El formulario busca por código o nombre y muestra 20 coincidencias por página. «Ver más coincidencias» recupera la página siguiente del servidor. Al editar un borrador, recupera los productos y las cantidades guardados. Antes de encolar el envío, el servidor comprueba cliente, líneas, precios y existencias del catálogo sincronizado. El simulador decide la disponibilidad definitiva. El vendedor también puede cancelar un borrador o preparar uno nuevo a partir de un pedido rechazado.

### Atención operativa

En `/Integration/Attention`, operadores y administradores distinguen incidencias que requieren revisión, resultados por confirmar, plazos vencidos, demoras y envíos normales. Pueden filtrar por número, leer el último intento y consultar la próxima acción. Cuando se pierde la respuesta, el portal consulta primero la referencia original. Si el ERP ya guardó un recibo, recupera ese resultado. Si la consulta devuelve que el pedido no existe, puede volver a enviarlo. Las recuperaciones manuales autorizadas registran el motivo. [Prioridades y acciones del operador](docker/README.md#atención-operativa)

### Cartera comercial y suplencias

**Mi cartera** reúne los clientes del vendedor como titular o suplente vigente. **Cartera del equipo** permite al supervisor consultar los clientes de sus equipos y localizar suplencias próximas a vencer. En **Cartera comercial**, el administrador concede o revoca con motivo la cobertura de un cliente a otro vendedor activo del mismo equipo. Las fechas incluyen el primer y el último día completos, en horario de Lima.

La **cartera abierta** es el modo predeterminado. El vendedor puede preparar pedidos para cualquier cliente activo. Con `CustomerPortfolio:Restricted=true`, necesita titularidad o suplencia vigente. Si pierde la cobertura antes de confirmar, el servidor conserva las líneas del borrador y deniega el envío antes de crear el mensaje Outbox. Si la suplencia vence cuando el pedido ya está en cola, el portal continúa el envío o la consulta y conserva el titular de origen registrado en el borrador. [Comprobar una revocación con dos sesiones](docs/VISUAL-STUDIO.md#comprobar-una-suplencia)

El directorio de clientes, el catálogo, la gestión de usuarios y equipos, y la auditoría completan el recorrido. El **Asistente de búsqueda** interpreta expresiones como «pedidos rechazados de este mes» mediante reglas y expresiones regulares. Prepara filtros que el usuario puede abrir con los permisos de su cuenta. [Implementación de la búsqueda](src/Portal.Infrastructure/Services/Search/LocalSearchAssistant.cs)

Auditoría mantiene la búsqueda a la vista. Abre **Filtros** para combinar fechas de Perú, módulo, responsable, acción y referencia de seguimiento. Al cerrar el detalle con Escape vuelves al mismo evento. [Diseño compartido, diferencias por módulo y pruebas visuales](docs/DISENO-PORTAL.md)

## Arquitectura

La solución utiliza ASP.NET Core MVC y Razor, Identity, Entity Framework Core y SQL Server. El portal y el simulador tienen bases independientes. La comunicación entre ambos utiliza HTTPS, una clave API y referencias estables para reconocer un pedido repetido.

| Proyecto | Responsabilidad |
|---|---|
| [Portal.Web](src/Portal.Web/) | Interfaz MVC, autorización y trabajadores de sincronización y envío. |
| [Portal.Application](src/Portal.Application/) | Contratos de aplicación y datos que intercambian las capas. |
| [Portal.Domain](src/Portal.Domain/Portal.Domain/) | Entidades y estados del pedido y de la integración. |
| [Portal.Infrastructure](src/Portal.Infrastructure/) | Consultas y persistencia, reglas de cartera, seguimiento Outbox y cliente del ERP. |
| [ErpSimulator.Api](src/ErpSimulator.Api/) | Catálogo, existencias, reservas y recibos del simulador. |

El servicio de borradores comprueba la cobertura dentro de la transacción que pone el pedido en cola. El procesador Outbox coordina los envíos y las consultas por referencia. Al aceptar un pedido, el simulador guarda el recibo y la reserva de existencias en una sola transacción. [Servicio de borradores](src/Portal.Infrastructure/Services/Orders/OrderDraftService.cs) · [Procesador Outbox](src/Portal.Infrastructure/Integration/OrderOutboxProcessor.cs) · [Servicio de pedidos del ERP](src/ErpSimulator.Api/Services/Orders/ErpOrderService.cs)

## Evidencia

El 8 de diciembre se comprobó la instalación nueva, la actualización desde el esquema de `master` y el historial de cargos anteriores. En Windows, el administrador vio cinco equipos y un vendedor de Sur vio uno. Al abandonar Clientes, Kestrel registró 499 para la petición abandonada. La siguiente devolvió 200 y mostró C001–C010. La prueba de baja efectiva se hizo con cuentas sintéticas en una instalación aislada. [Resultados por entorno y por categoría ERP](docker/VALIDATION.md#cierre-del-8-de-diciembre-de-2026) · [Manual en PDF](docs/Manual-PortalPedidos.pdf) · [Manual editable en Word](docs/Manual-PortalPedidos.docx)

![Roles y permisos en el portal Windows de demostración a 1440 × 900](docs/IMAGES/roles-windows.png)

[Ver «Administrador» en móvil y tema oscuro](docs/IMAGES/roles-movil-oscuro.png)

| Escenario reproducido en Docker | Resultado |
|---|---|
| Dos usuarios editan el mismo borrador en Chromium | La segunda escritura recibe HTTP 409 y la recarga recupera los valores guardados. |
| El ERP está detenido al enviar | El pedido permanece en cola. Al volver el ERP, la consulta y el reintento producen un único recibo. |
| Dos administradores registran suplencias superpuestas | Se guarda una suplencia y la otra solicitud recibe HTTP 409. |
| Revocación o vencimiento antes del envío | En cada caso SQL conserva dos líneas y registra cero mensajes Outbox para el borrador. |
| Vencimiento después de encolar | El ERP confirma el pedido ya encolado con un recibo y una reserva de dos unidades. |

El informe incluye los identificadores del simulador, los resultados observados en Chromium y las comprobaciones en SQL. La solución se compiló en Windows. Para cargar los cinco equipos, la matriz de cargos y los ejemplos de Atención operativa en la instalación de Windows, usa la [carga local de desarrollo](docs/VISUAL-STUDIO.md#dónde-consultar-los-equipos-existentes). [Informe de validación](docker/VALIDATION.md) · [Reproducir las pruebas](docker/README.md#pruebas-de-captura-de-pedidos)

<details>
<summary>Capturas del portal y de un pedido confirmado</summary>

Las capturas de la galería corresponden a una demostración anterior. El detalle del pedido **#1008** muestra el resultado y su referencia en el ERP simulado.

![Detalle del pedido 1008 confirmado](docs/IMAGES/Pedido%20detalle.png)

![Referencia ERP e historial del pedido 1008](docs/IMAGES/Referencia%20ERP%20Pedido.png)

[Galería completa](docs/IMAGES/)

</details>

## Autor

**Fabrizio Antonio Marquez Rojas**

Desarrollador de software y estudiante de Ingeniería de Software, con interés en desarrollo backend con .NET, bases de datos e integraciones empresariales. [Perfil en GitHub](https://github.com/fmarquezrojas-dev)
