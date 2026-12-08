# Diseño de PortalPedidos

La aplicación MVC sirve DM Sans y el repertorio Lucide desde `Portal.Web/wwwroot`. Los colores, la tipografía, las superficies, los paneles y los puntos de corte están en `wwwroot/css/portal.css`. `wwwroot/css/site.css` integra los formularios Razor y los controles Bootstrap con el mismo tema. Las vistas de `Views/Shared` reúnen la navegación, la cabecera de módulo, los indicadores, la búsqueda, la paginación y el panel lateral. [Prototipo aprobado](../docs%20dise%C3%B1o%20nuevo/portalpedidos-ui/index.html)

| Ruta | Adaptación a los datos y acciones del portal |
| --- | --- |
| `/Audit` | Los resultados corresponden a la acción registrada. Un envío en cola aparece pendiente aunque el pedido se haya confirmado después. Los códigos históricos sin clasificación aparecen como «Registrado». Las barras representan el acumulado de los últimos ocho eventos de la consulta. El panel conserva el detalle técnico, los enlaces al pedido o al envío y la actividad de la misma referencia. El filtro de seguimiento acepta el GUID completo. |
| `/Orders` | Incluye los cinco estados del pedido y el importe referencial con su moneda. La exportación CSV conserva los filtros y el límite existente. El detalle lleva a la edición, copia, cancelación, envío o impresión cuando corresponde. |
| `/Customers` | El directorio distingue activo, inactivo y elegibilidad para pedidos. La ficha muestra el código ERP, la actualización y las acciones permitidas. El sistema administra los responsables en Cartera. El directorio no registra sede ni un estado «En revisión». |
| `/Catalog` | Muestra productos activos, unidad, precio y existencias del almacén 01. «Sin existencias» cuenta lecturas de cero. Una lectura ausente se identifica por separado. El modelo carece de umbral de reposición y de categoría de producto. |
| `/CustomerPortfolio`, `/MyPortfolio`, `/TeamPortfolio` | La cartera administrativa cuenta los clientes de la consulta, los activos y los que carecen de responsable, antes de paginar. Las pestañas filtran por situación de la asignación. Las carteras del vendedor y del supervisor muestran titularidad, equipo y vigencia de las suplencias según el rol. El listado de cartera no calcula ventas por cuenta. |
| `/Teams`, `/Users`, `/Roles` | Equipos muestra miembros, supervisor y actividad. Usuarios cuenta cuentas activas y administradores. La ficha de cada rol reúne su responsabilidad, registro, accesos y número de usuarios asignados y activos. El modelo carece de sedes de equipo y de la clasificación interno/externo de la muestra. |
| `/Integration/Attention`, `/Integration` | La bandeja cuenta operaciones abiertas, resultados por confirmar y casos de revisión. El monitor cuenta envíos registrados, integrados y detenidos para revisión. El detalle conserva los intentos y la recuperación. El portal no administra un inventario de conexiones. |
| `/Dashboard`, `/SearchAssistant` | Resumen usa los pedidos visibles para el usuario y los indicadores autorizados. El asistente interpreta la pregunta y abre el listado filtrado. No agrega un recuento global de registros de módulos con permisos distintos. |

La navegación muestra los módulos autorizados. En móvil, la fila prioriza la identidad y el estado del registro. Auditoría, Clientes, Catálogo y Roles abren su ficha con el nombre o la flecha. El resto de las operaciones conserva sus rutas de detalle. La bandeja operativa y las tablas de líneas admiten desplazamiento horizontal con teclado.

Los listados usan `Views/Shared/_EmptyList.cshtml` para explicar qué falta cuando la consulta queda vacía y ofrecer la limpieza de filtros. La paginación de Atención, Mi cartera y Cartera del equipo usa los mismos controles que Auditoría y conserva los filtros de la ruta. La vista de impresión de Pedidos recoge el tema elegido y permite cambiarlo con el teclado. En papel o PDF usa una hoja A4 clara sin la barra de acciones.

## Verificación local

Con la demo Docker iniciada y con pedidos y eventos registrados, ejecuta desde la raíz:

```powershell
dotnet build PortalPedidos.slnx -c Release
.\artifacts\capture-venv\Scripts\python.exe -B docker\ui-design-test.py
.\docker\Test-Capture.ps1 -Python (Resolve-Path artifacts/capture-venv/Scripts/python.exe).Path -Portfolio
```

La prueba de diseño compara posiciones y estilos calculados con el HTML de referencia, prueba los paneles con teclado y guarda las capturas y el informe JSON en `artifacts/redesign`. La suite de captura crea sus propios datos y guarda los informes funcionales en `artifacts/portalpedidos-capture-*`. [Preparación del entorno de pruebas](../docker/README.md)

Para comprobar también altas de usuarios y equipos, incorporación y retiro de vendedores, copia de un pedido rechazado, cancelación del nuevo borrador y las carteras móviles de vendedor y supervisor, inicia los tres servicios de la copia temporal que imprimió `Test-Capture.ps1 -Portfolio`. Pasa esa carpeta a `docker/ui-design-test.py --demo <carpeta> --admin-actions` con el mismo intérprete. Las escrituras de esta prueba se limitan a la copia de captura.
### Perfil profesional en Usuarios

En **Usuarios → Administrar usuario**, el perfil reúne el área, el cargo y su función. La misma ficha enlaza los equipos comerciales activos en los que la persona supervisa o tiene una membresía vigente. El administrador puede guardar el cargo en un formulario propio. Los permisos se gestionan en el formulario de accesos de Identity. La ficha de equipo muestra el cargo registrado junto al supervisor y a los miembros actuales.

La migración `AddProfessionalPositions` instala los cinco cargos iniciales. `PositionAccessAndDevelopmentScenarios` amplía el catálogo a trece y documenta el alcance de acceso previsto. `DocumentRecoveryPermission` precisa el permiso de recuperación ERP. **Roles y permisos → Cargos y áreas** muestra la matriz completa. Identity aplica los roles asignados a cada cuenta.

Una persona puede ejercer varios cargos. **Finalizar asignación** pide un motivo y cierra solo el cargo elegido. El historial de la ficha muestra quién lo finalizó y la fecha efectiva en hora de Lima. Las listas de Usuarios y Equipos muestran el cargo vigente asignado más recientemente. La migración `TrackEmploymentAssignments` incorpora los cargos previos y recupera su fecha de alta y su autor cuando constan en auditoría.

**Registrar cese** surte efecto al guardar. En el directorio de esta instalación, cierra los cargos, las membresías, la supervisión de equipos activos, la cartera de la persona y sus suplencias vigentes o futuras. El equipo de un supervisor cesado sigue activo y muestra «Sin supervisor asignado». El cese retira los roles y el acceso, incluso en la siguiente solicitud de una sesión abierta. Los pedidos conservan su titular y su equipo históricos. Solo administración puede consultar el motivo en la ficha de la persona. **Cuenta activa** sigue disponible para suspensiones temporales de acceso.

Las referencias de los cinco cargos iniciales se recogen a continuación. Los ocho incorporados después son Gerente general, Jefe comercial, Coordinador de logística y despacho, Jefe de operaciones, Analista administrativo, Analista de integraciones ERP, Auditor interno y Administrador del portal.

La captura muestra la vista Razor en Windows, con datos de demostración y el foco de teclado visible. [Roles y permisos a 1440 × 900](IMAGES/roles-windows.png)

En móvil, el título «Administrador del sistema» ocupa dos líneas y el identificador «Administrador» se lee completo. El enlace «Saltar al contenido» aparece al recibir el foco de teclado. [Roles y permisos a 390 × 844 en tema oscuro](IMAGES/roles-movil-oscuro.png)

| Área | Cargo | Referencia profesional |
| --- | --- | --- |
| Gestión comercial | Ejecutivo de cuentas corporativas | [GitLab, gestión de cuentas](https://handbook.gitlab.com/job-description-library/sales/enterprise-account-executive/) |
| Preventa e ingeniería de soluciones | Arquitecto de soluciones | [GitLab, arquitectura de soluciones](https://handbook.gitlab.com/job-description-library/sales/solutions-architect/) |
| Consultoría funcional | Analista de negocio | [Marco profesional digital del Reino Unido, análisis de negocio](https://understand-digital-data-roles-skills.service.gov.uk/role/business-analyst/) |
| Servicios profesionales | Ingeniero de implementación | [GitLab, servicios profesionales](https://handbook.gitlab.com/job-description-library/sales/professional-services-engineer/) |
| Entrega de servicios | Responsable de entrega de servicios | [Marco profesional digital del Reino Unido, entrega de servicios](https://understand-digital-data-roles-skills.service.gov.uk/role/delivery-manager/) |
