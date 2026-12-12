# PortalPedidos

[![Captura de pedidos](https://github.com/fmarquezrojas-dev/PortalPedidos/actions/workflows/capture.yml/badge.svg?branch=master)](https://github.com/fmarquezrojas-dev/PortalPedidos/actions/workflows/capture.yml) · [Cambios recientes](CHANGELOG.md) · [Resultados con Grafana k6](#pruebas-y-resultados)

**Del borrador del vendedor a la confirmación del ERP.** PortalPedidos es una aplicación web de gestión comercial en .NET 10. Permite preparar pedidos, distribuir una cartera de clientes entre vendedores y seguir cada envío hasta conocer su resultado. El repositorio incluye un **simulador ERP** con catálogo, precios, existencias y recibos para que puedas probar el recorrido completo en tu equipo.

[Probar con Docker](#probar-con-docker-desktop) · [Abrir en Windows](#ejecutar-en-windows-con-sql-server) · [Ver los 11 módulos](#los-once-módulos) · [Leer el manual en PDF](docs/Manual-PortalPedidos.pdf) · [Explorar los archivos](#archivos-del-repositorio)

![Pantalla de Roles y permisos de la aplicación en Windows, con navegación lateral y directorio de roles](docs/IMAGES/roles-windows.png)

*Captura de la aplicación a 1440 × 900.* [Ver la misma sección en móvil y tema oscuro](docs/IMAGES/roles-movil-oscuro.png)

## Qué ocurre con un pedido

1. **Cliente y borrador.** El vendedor busca por nombre o código, selecciona un cliente y añade productos y cantidades. El catálogo se consulta en páginas de 20 coincidencias. Puede guardar el borrador, volver a editarlo o cancelarlo.
2. **Revisión y envío.** El portal comprueba la cartera, las líneas, los precios y las existencias conocidas. Al confirmar, guarda en la misma transacción el cambio a **Pendiente de integración** y el mensaje que debe entregar al ERP.
3. **Decisión del ERP.** El simulador comprueba el pedido con su propio inventario. Si lo acepta, registra el recibo y la reserva de existencias. El detalle del portal muestra **Confirmado** y la referencia ERP. Si lo rechaza, el vendedor puede consultar el motivo y preparar otro borrador a partir del pedido.
4. **Respuesta incierta.** Si se corta la comunicación, el operador puede abrir el intento y consultar la próxima comprobación. El portal vuelve a preguntar por la referencia original antes de decidir si corresponde reenviar. Así, un vendedor puede volver al mismo pedido y averiguar qué ocurrió.

En la prueba del **pedido #1005** se perdió la respuesta después de que el ERP aceptara siete unidades. La consulta posterior recuperó la aceptación. Al comparar las bases antes y después, se encontró **un pedido, un mensaje de salida, un recibo y siete unidades reservadas**. [Ver el registro de la prueba](docs/evidencia/2026-12-08/capture-lost-response.json)

### Disponibilidad y revisión de pedidos

Al crear o editar un pedido, el vendedor ve las unidades enteras disponibles en el almacén 01 y la hora de la lectura en Lima. Puede guardar un borrador con faltantes. Antes de enviarlo, ve juntos los cambios de precio, las cantidades pendientes y los productos que debe corregir. El vendedor acepta los nuevos importes al editar y guardar.

El servidor vuelve a validar la cartera y las existencias antes de encolar. Si la lectura falta o ha vencido, conserva el borrador y bloquea el envío. Si dos vendedores solicitan las últimas unidades, el ERP decide qué pedido acepta y reserva el stock.

[Ver la revisión en móvil](docs/bloque-2/evidencia/verificado-Submit-dark-390.png) · [Casos de concurrencia y recuperación](docs/bloque-2/README.md)

## Probar con Docker Desktop

Esta opción instala el portal, el simulador y SQL Server Developer en contenedores. En Windows necesitas Git, Docker Desktop con **contenedores Linux x64**, Compose y acceso a los registros de imágenes. El puerto local predeterminado es el **8271**.

```powershell
git clone https://github.com/fmarquezrojas-dev/PortalPedidos.git
Set-Location .\PortalPedidos
.\AbrirPortalDocker.cmd
```

1. En la primera ejecución, confirma con **S** la preparación. El inicializador construye las aplicaciones, genera las credenciales y los certificados de esta copia, aplica las migraciones y carga el catálogo y las cuentas de muestra.
2. Cuando los servicios estén listos, abre `https://localhost:8271/Account/Login`. Para que Windows reconozca el certificado de esa instalación, sigue el paso de confianza de la guía. [Certificados y navegador](docker/README.md#certificados-y-navegador)
3. Entra con `vendedor@portal.test` para crear pedidos, `operador@portal.test` para seguir los envíos o `admin@portal.test` para administrar. La contraseña **inicial** de Docker se genera en tu copia y se guarda en `.docker-local/seed-password`.
4. En usos posteriores, haz doble clic en **AbrirPortalDocker.cmd**. El lanzador inicia Docker Desktop si hace falta y abre el navegador. Para ver el estado de los contenedores, ejecuta `docker compose ps` desde esta carpeta. Para detener la demo conservando sus volúmenes, usa `docker compose stop`.

| Servicio de Compose | Qué hace |
| --- | --- |
| `portal` | Sirve la aplicación web y publica el acceso HTTPS local. |
| `erp` | Atiende las consultas de catálogo y recibe pedidos en la red interna de Compose. |
| `sql` | Conserva las bases `PortalPedidosDockerDemo` y `ErpSimulatorDockerDemo` en un volumen. |
| `setup` | Prepara certificados y secretos durante la inicialización. Su trabajo es temporal. |

Las cuentas y el catálogo se crean en una instalación nueva. Los equipos y pedidos que aparecen en las capturas corresponden a datos de demostración cargados después. La guía explica cómo reproducirlos, abrir otra copia en un puerto distinto y diagnosticar el arranque. [Guía completa de Docker](docker/README.md)

### Primer pedido de demostración

Entra como vendedor y abre **Nuevo pedido**. Con el catálogo inicial, busca **C001 · Ferretería Central** y añade una unidad de **P001 · Cemento Portland 42.5 kg**. Al guardar, el borrador muestra **PEN 32.00**. Anota su número, elige **Revisar y enviar**, marca la confirmación y pulsa **Confirmar envío**. Recarga el detalle para ver el resultado, la referencia ERP y el historial. Luego entra como operador y busca el número en **Integraciones → Monitor completo e historial**. Los envíos que aún necesitan seguimiento aparecen en **Atención operativa**.

## Ejecutar en Windows con SQL Server

Puedes trabajar con el portal y el simulador como procesos .NET locales y mantener Docker Desktop cerrado. Necesitas el **SDK de .NET 10**, SQL Server para Windows y, si vas a depurar con F5, **Visual Studio 2026** con la carga de trabajo de ASP.NET.

1. Sigue la guía para configurar las conexiones y la clave compartida, aplicar las migraciones y crear las cuentas iniciales. En Windows eliges la contraseña de cada cuenta nueva al ejecutar la semilla. [Preparar Windows y cargar los datos](docs/VISUAL-STUDIO.md)
2. Para uso diario, haz doble clic en **IniciarPortal.cmd**. Para depurar, abre **PortalPedidos.slnx**, selecciona el perfil **Portal completo** y pulsa **F5**. Ese perfil inicia tanto el portal como el ERP.
3. Abre `https://localhost:7271/Account/Login`. Puedes comprobar la disponibilidad en `https://localhost:7271/health/ready` para el portal y `https://localhost:7117/health/ready` para el simulador.

**Por qué puedes ver equipos distintos en 7271 y 8271.** Windows usa `PortalDb` y `ErpSimulatorDb` en su servidor SQL. Docker usa otras dos bases dentro de Compose. Cada instalación conserva sus cuentas, equipos y pedidos, aunque uses el mismo correo en ambas. Dentro de una instalación, el rol y las asignaciones del usuario también determinan qué equipos ve. [Cargar y consultar los equipos de demostración en Windows](docs/VISUAL-STUDIO.md#dónde-consultar-los-equipos-existentes)

## Los once módulos

El menú presenta las opciones que puede utilizar la cuenta conectada. Estas son las rutas de la aplicación y lo que se puede hacer en cada una.

| Módulo | Ruta | Para qué sirve |
| --- | --- | --- |
| Resumen | `/Dashboard` | Consultar la distribución de pedidos y los indicadores disponibles para la cuenta. |
| Asistente de búsqueda | `/SearchAssistant` | Escribir «pedidos rechazados de este mes» y abrir el listado con los filtros preparados por el intérprete local. |
| Pedidos | `/Orders` | Capturar, editar y enviar borradores, consultar los cinco estados, imprimir el detalle y exportar a CSV el listado filtrado. |
| Clientes | `/Customers` | Buscar por código o nombre, consultar la ficha y comprobar si el cliente está habilitado para pedidos. |
| Catálogo | `/Catalog` | Consultar productos activos, unidad, precio y existencias sincronizadas del almacén 01. |
| Cartera comercial | `/CustomerPortfolio`, `/MyPortfolio`, `/TeamPortfolio` | Asignar responsables, gestionar suplencias y consultar la cartera propia o del equipo según el rol. |
| Equipos | `/Teams` | Consultar actividad, miembros y supervisor. Administración puede crear equipos y gestionar sus integrantes. |
| Integraciones | `/Integration/Attention`, `/Integration` | Priorizar envíos abiertos, leer intentos y consultar el historial por pedido. Las recuperaciones manuales autorizadas registran su motivo. |
| Auditoría | `/Audit` | Seguir una operación por correo, código o referencia y acotar por fecha de Perú, módulo, responsable y acción. |
| Usuarios | `/Users` | Administrar cuentas y accesos, consultar cargos y equipos, finalizar una asignación laboral o registrar un cese. |
| Roles y permisos | `/Roles` | Consultar las responsabilidades y los accesos de cada rol, las cuentas asignadas y la matriz de trece cargos y áreas. |

### Equipos, cartera y acceso

Un **equipo** reúne a un supervisor y sus vendedores. La **cartera** vincula a un cliente con la persona que lo atiende. Una **suplencia** permite que otro vendedor activo del mismo equipo cubra a ese cliente durante un período. El primer y el último día cuentan completos en horario de Lima.

La cartera es **abierta** por defecto. Si la instalación activa `CustomerPortfolio:Restricted=true`, el vendedor necesita titularidad o suplencia vigente para enviar. Si la cobertura termina antes de confirmar, conserva el borrador y sus líneas. Si termina después de poner el pedido en cola, el envío sigue su curso y conserva el titular registrado. [Prueba de revocación y vencimiento](docs/evidencia/2026-12-08/capture-portfolio.json)

El **cargo profesional** describe la función de una persona, por ejemplo, ejecutivo de cuentas o arquitecto de soluciones. Los **roles de Identity** determinan sus permisos efectivos. Finalizar uno de varios cargos conserva los demás. Registrar un cese cierra las relaciones comerciales, retira los accesos y revoca la sesión en su siguiente petición. Los pedidos y la auditoría conservan el historial. [Perfil profesional y cese](docs/DISENO-PORTAL.md#perfil-profesional-en-usuarios)

### Qué ve el vendedor y qué ve el operador

El vendedor sigue cinco estados de negocio en **Pedidos**. Un pedido empieza como **Borrador**, puede quedar **Cancelado** antes del envío y pasa a **Pendiente de integración** cuando se encola. La decisión del ERP lo deja **Confirmado** o **Rechazado**.

El operador ve la misma operación desde la bandeja de trabajo. Las cinco categorías son **Requiere revisión**, **Resultado ERP por confirmar**, **Procesamiento con plazo vencido**, **Pendiente con demora** y **Seguimiento normal**. Desde cada una puede abrir el intento y consultar la próxima acción. Los envíos resueltos siguen disponibles en el monitor histórico. [Prioridades, plazos y acciones](docker/README.md#atención-operativa)

## Diseño de la interfaz

El rediseño reúne navegación adaptable, tipografía **DM Sans**, iconos Lucide, temas claro y oscuro y estados identificados con texto y color. En el directorio de Clientes puedes buscar, abrir la ficha y volver a la misma fila. En Auditoría puedes ajustar los filtros, abrir el detalle con el teclado y cerrarlo con Escape. En una pantalla estrecha se da prioridad al registro, su estado y el acceso al detalle.

Para explorar el diseño sin instalar la aplicación, clona o descarga el repositorio y abre **docs/portalpedidos-ui/index.html** en tu navegador. El prototipo incluye once módulos con datos de muestra; la aplicación MVC obtiene los suyos de SQL Server. La guía de implementación documenta cómo se adaptó cada pantalla a sus datos y permisos. [Prototipo y ocho capturas](docs/portalpedidos-ui/LEEME.md) · [Diseño aplicado en el portal](docs/DISENO-PORTAL.md)

## Arquitectura

PortalPedidos utiliza **ASP.NET Core MVC y Razor, C#, ASP.NET Core Identity, Entity Framework Core y SQL Server**. El portal y el simulador se comunican por HTTPS con una clave de API. Cada aplicación es responsable de su base de datos.

| Proyecto de la solución | Responsabilidad |
| --- | --- |
| [Portal.Web](src/Portal.Web/) | Vistas Razor, controladores, autorización y servicios en segundo plano para sincronizar y enviar. |
| [Portal.Application](src/Portal.Application/) | Contratos y datos que intercambian la interfaz y los servicios de aplicación. |
| [Portal.Domain](src/Portal.Domain/Portal.Domain/) | Entidades, estados de pedidos y reglas del dominio. |
| [Portal.Infrastructure](src/Portal.Infrastructure/) | Consultas y persistencia con EF Core, cartera, cliente ERP y procesamiento de mensajes de salida. |
| [ErpSimulator.Api](src/ErpSimulator.Api/) | API independiente de catálogo, disponibilidad, recepción de pedidos, reservas y consulta de recibos. |

El patrón **Outbox** permite guardar el pedido y su mensaje como una sola operación en el portal. Un trabajador entrega ese mensaje usando una referencia estable. Por su parte, el simulador registra el recibo y la reserva en una transacción. Esa separación permite recuperar el resultado de un envío interrumpido y evita reservar dos veces las mismas unidades. [Servicio de borradores](src/Portal.Infrastructure/Services/Orders/OrderDraftService.cs) · [Procesador Outbox](src/Portal.Infrastructure/Integration/OrderOutboxProcessor.cs) · [Recepción en el ERP](src/ErpSimulator.Api/Services/Orders/ErpOrderService.cs)

La sincronización valida la lectura completa del catálogo antes de aplicarla. Con un catálogo equivalente, EF Core actualiza solo el estado de sincronización. Las migraciones registran la unidad revisada por línea y el control de lectura completa. [Decisiones técnicas y reversión](docs/bloque-2/DECISIONES-TECNICAS.md)

## Pruebas y resultados

### Laboratorio del 12 de diciembre de 2026

| Prueba con datos sintéticos | Resultado observado |
| --- | --- |
| [Grafana k6 · Bloque 1](docs/performance/INFORME.md) | 42.532 solicitudes y 2.052 pedidos confirmados en 17 pruebas y 7 calentamientos. Una ejecución superó el umbral p95 de edición. |
| [Catálogo equivalente](docs/bloque-2/evidencia/sync.csv) | En tres ciclos de 25.000 filas comerciales, las entidades guardadas por ciclo bajaron de 25.001 a 1. |
| [Carga mixta · Bloque 2](docs/bloque-2/RENDIMIENTO-ANTES-DESPUES.md) | Cinco sesiones, 5.691 solicitudes y 90 pedidos confirmados. El mayor p95 de encolado fue 22,28 ms. Hasta la decisión del ERP llegó a 9,09 s, con 9,08 s de espera antes del intento. |
| [Mantenimiento](docs/bloque-2/evidencia/nuget-despues.json) | EF Core e Identity para EF Core en 10.0.16. La auditoría de NuGet de los cinco proyectos no reportó vulnerabilidades directas ni transitivas. |

Para compilar, ejecuta `dotnet build PortalPedidos.slnx -c Release` con el SDK de .NET 10. Para probar el flujo en un proyecto Compose aislado, sigue los [requisitos del laboratorio](docs/performance/README.md) y ejecuta `./scripts/Test-Performance.ps1 -Profile Smoke` desde PowerShell. Los informes quedan en `artifacts/portalpedidos-perf-*/`.

[Reproducir el Bloque 2](docs/bloque-2/REPRODUCIR.md) · [Flujo manual de rendimiento](.github/workflows/performance.yml) · [Alcance y pendientes](docs/bloque-2/CONTINUIDAD.md)

### Validación anterior

La validación del **8 de diciembre de 2026** registra el entorno y la evidencia de cada recorrido. Los números de pedido y las cantidades que aparecen en los informes pertenecen a sus respectivas instalaciones de prueba.

| Entorno | Resultado registrado |
| --- | --- |
| Docker y SQL Server aislados | Pasaron ocho grupos HTTP y las pruebas de captura, concurrencia, atención y cartera. Un segundo editor recibió HTTP 409 al guardar un borrador ya modificado. La recuperación del pedido #1005 dejó un único recibo. |
| Instalación y actualización | Una instalación nueva aplicó nueve migraciones del portal y dos del ERP. Al actualizar la base anterior coincidieron las huellas de 510 clientes, 23 asignaciones, tres membresías, un pedido y su línea. |
| Windows y Visual Studio | Los cinco proyectos compilaron en Release con cero errores y cuatro advertencias CS8602 documentadas. Se registraron dos ciclos con F5 y una prueba de navegación de 28 vueltas y 561 acciones. |
| Interfaz y teclado | Se comprobaron once rutas a 1440 × 900 y 390 × 844 en ambos temas. Las 44 combinaciones admitieron foco de teclado y se registraron 24 aperturas de detalle con Enter. |
| GitHub Actions | El flujo de captura compila en Release y ejecuta sobre Compose la comparación con el esquema anterior, la atención operativa y la cartera. Cada ejecución publica sus informes JSON como artefactos. |

[Resultados y condiciones de reproducción](docker/VALIDATION.md) · [Pruebas de captura paso a paso](docker/README.md#pruebas-de-captura-de-pedidos) · [Historial de CI](https://github.com/fmarquezrojas-dev/PortalPedidos/actions/workflows/capture.yml)

## Archivos del repositorio

Este mapa incluye todas las entradas de la raíz. Los enlaces de carpeta abren su contenido completo en GitHub. En un clon puedes ejecutar `git ls-files` para enumerar cada archivo versionado.

| Carpeta de la raíz | Qué encontrarás |
| --- | --- |
| [docs/](docs/) | Manuales, rediseño aprobado, guías de Windows e interfaz, capturas y evidencias. El desglose está debajo. |
| [src/](src/) | Los cinco proyectos de la solución descritos en Arquitectura y [Shared](src/Shared/), que contiene código compartido de arranque y demostración. |
| [docker/](docker/) | Instalación, contenedores, configuración SQL, datos de prueba, pruebas HTTP y de navegador, utilidades y resultados documentados. |
| [performance/](performance/) | Escenarios k6, datos sintéticos y conciliación de pedidos. |
| [tests/](tests/) | Validación del catálogo, contratos y regresiones comerciales. |
| [scripts/](scripts/) | [Iniciar los servicios locales](scripts/Iniciar-ServiciosLocales.ps1) y [cargar la demostración local](scripts/Cargar-DemoLocal.ps1). |
| [.github/](.github/) | [Workflow de compilación y pruebas](.github/workflows/capture.yml) para GitHub Actions. |
| [ClassLibrary1/](ClassLibrary1/) | Biblioteca con solución propia, independiente de los cinco proyectos de PortalPedidos. |

| Archivo de la raíz | Para qué sirve |
| --- | --- |
| [CHANGELOG.md](CHANGELOG.md) | Cambios por bloque y enlaces a evidencias. |
| [README.md](README.md) | Presentación del proyecto, instalación y mapa del repositorio. |
| [PortalPedidos.slnx](PortalPedidos.slnx) | Solución principal para abrir en Visual Studio o compilar con el SDK de .NET. |
| [PortalPedidos.slnLaunch](PortalPedidos.slnLaunch) | Perfil compartido de Visual Studio para iniciar juntos el portal y el simulador. |
| [AbrirPortalDocker.cmd](AbrirPortalDocker.cmd) | Lanzador de Windows para preparar o abrir la instalación Docker. |
| [IniciarPortal.cmd](IniciarPortal.cmd) | Lanzador para ejecutar los servicios .NET con el SQL Server de Windows. |
| [compose.yaml](compose.yaml) | Servicios, red, volúmenes y puerto de la demostración en contenedores. |
| [.env.example](.env.example) | Plantilla para configurar el nombre del proyecto Compose y el puerto HTTPS de una copia. |
| [.dockerignore](.dockerignore) | Exclusiones del contexto de construcción de las imágenes. |
| [.gitattributes](.gitattributes) | Reglas de Git para el tratamiento de archivos y finales de línea. |
| [.gitignore](.gitignore) | Exclusiones de archivos locales, secretos y resultados generados. |

**Dentro de docs/**

| Recurso | Contenido |
| --- | --- |
| [Manual en PDF](docs/Manual-PortalPedidos.pdf) · [Original editable en Word](docs/Manual-PortalPedidos.docx) | Dos formatos de la misma edición del manual. |
| [DISENO-PORTAL.md](docs/DISENO-PORTAL.md) · [VISUAL-STUDIO.md](docs/VISUAL-STUDIO.md) | Decisiones de interfaz por módulo, preparación de Windows, arranque con F5 y diagnóstico. |
| [portalpedidos-ui/](docs/portalpedidos-ui/) | Rediseño aprobado. Incluye [HTML interactivo](docs/portalpedidos-ui/index.html), [guía de referencia](docs/portalpedidos-ui/LEEME.md), [pautas de implementación](docs/portalpedidos-ui/IMPLEMENTAR.md) y [ocho capturas de referencia](docs/portalpedidos-ui/capturas/). |
| [portalpedidos-ui/estilos/](docs/portalpedidos-ui/estilos/) | [CSS de referencia](docs/portalpedidos-ui/estilos/referencia.css), [fuente DM Sans](docs/portalpedidos-ui/estilos/dm-sans.woff2), [iconos Lucide](docs/portalpedidos-ui/estilos/iconos.svg) y [licencias](docs/portalpedidos-ui/estilos/licencias/). |
| [IMAGES/](docs/IMAGES/) | Capturas de la aplicación, incluidas las de Roles en Windows y móvil y las del seguimiento de un pedido. |
| [evidencia/](docs/evidencia/) | Informes de las pruebas del [8 de diciembre](docs/evidencia/2026-12-08/) y de la [validación histórica de noviembre](docs/evidencia/2026-11-25/). |

**Dentro de docker/** encontrarás la [guía de instalación](docker/README.md), el [informe de validación](docker/VALIDATION.md), el [inicializador](docker/Initialize-Demo.ps1), el [arranque al entrar en Windows](docker/Inicio-Windows.ps1) y el [ejecutor de pruebas](docker/Test-Capture.ps1). Las pruebas de [diseño](docker/ui-design-test.py), [atención operativa](docker/operational_test.py) y [cartera](docker/portfolio_test.py) acompañan a las utilidades de [vigencia de suplencias](docker/PortfolioClockCheck/) y [revisión comercial](docker/RevisionComercial/).

## Autor

**Fabrizio Antonio Marquez Rojas** · Desarrollador de software y estudiante de Ingeniería de Software, con interés en desarrollo backend con .NET, bases de datos e integraciones empresariales. [Perfil en GitHub](https://github.com/fmarquezrojas-dev)
