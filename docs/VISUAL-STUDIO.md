# PortalPedidos en Visual Studio

El perfil compartido **Portal completo** inicia el portal y el simulador con HTTPS. Esta instalación utiliza dos bases de desarrollo en SQL Server para Windows. Los comandos se ejecutan desde la raíz del repositorio en PowerShell.

## Preparar el entorno

Instala Visual Studio 2026 con la carga de trabajo de ASP.NET, el SDK de .NET 10 y una instancia de SQL Server con permisos para crear y migrar las dos bases. Configura la confianza en el certificado TLS de SQL Server para el nombre que se usará en las conexiones.

```powershell
dotnet restore PortalPedidos.slnx
dotnet dev-certs https --trust
$env:ASPNETCORE_ENVIRONMENT = "Development"
```

En **Administrar secretos de usuario** de cada proyecto ejecutable, configura estos valores. Sustituye `SERVIDOR_SQL` por el nombre del servidor y `CLAVE_COMPARTIDA` por la misma clave aleatoria en ambos proyectos. Una clave de 32 bytes aleatorios codificados en Base64 cumple la longitud que exige el simulador (32 a 512 caracteres). Los ejemplos usan autenticación integrada de Windows.

**Portal.Web**

```json
{
  "ConnectionStrings": {
    "PortalDb": "Server=SERVIDOR_SQL;Database=PortalDb;Integrated Security=True;Encrypt=True;TrustServerCertificate=False"
  },
  "Erp": {
    "BaseUrl": "https://localhost:7117/",
    "ApiKey": "CLAVE_COMPARTIDA"
  }
}
```

**ErpSimulator.Api**

```json
{
  "ConnectionStrings": {
    "ErpSimulatorDb": "Server=SERVIDOR_SQL;Database=ErpSimulatorDb;Integrated Security=True;Encrypt=True;TrustServerCertificate=False"
  },
  "Simulator": {
    "ApiKey": "CLAVE_COMPARTIDA"
  }
}
```

## Cargar esquema y datos

Utiliza la CLI de EF Core compatible con los paquetes 10.0.12 de la solución. Si falta la herramienta, instálala con `dotnet tool install --global dotnet-ef --version 10.0.12`.

```powershell
dotnet ef database update --project src/Portal.Infrastructure --startup-project src/Portal.Web --context PortalDbContext
dotnet ef database update --project src/ErpSimulator.Api --startup-project src/ErpSimulator.Api --context ErpSimulatorDbContext
dotnet run --project src/ErpSimulator.Api --no-launch-profile -- --environment Development --seed-catalog
dotnet run --project src/Portal.Web --no-launch-profile -- --environment Development --seed-roles --seed-users
```

La semilla crea 10 clientes, 30 productos y sus existencias en el simulador. En el portal prepara los roles y las cuentas `admin@portal.test`, `vendedor@portal.test` y `operador@portal.test`. Ejecuta la semilla en una consola interactiva. Solicita una contraseña de al menos 12 caracteres por cada cuenta nueva, con mayúscula, minúscula, dígito y símbolo.

## Iniciar con F5

1. Abre [PortalPedidos.slnx](../PortalPedidos.slnx), selecciona **Portal completo** y pulsa **F5**. El [perfil de inicio](../PortalPedidos.slnLaunch) arranca ERP y portal. Utiliza los perfiles `https`.
2. Comprueba `https://localhost:7117/health/ready` para el ERP y `https://localhost:7271/health/ready` para el portal. Un HTTP 200 indica que el servicio puede acceder a su base.
3. Entra en `https://localhost:7271/Account/Login` como vendedor y abre **Catálogo**. El trabajador sincroniza los datos del simulador.

Si el botón verde muestra **Portal.Web / https**, F5 inicia únicamente la web. En la barra de herramientas abre el desplegable del proyecto de inicio, selecciona **Portal completo** y pulsa **F5**. Si el perfil no aparece, abre la solución completa y, en sus propiedades de inicio, selecciona varios proyectos y marca **Iniciar** para **ErpSimulator.Api** y **Portal.Web**. El ERP atiende el catálogo y la integración. Identity comprueba el acceso en la base configurada por **Portal.Web**.

En este equipo, los secretos de desarrollo apuntan a **PortalDb** y **ErpSimulatorDb** en SQL Server de Windows. Docker utiliza **PortalPedidosDockerDemo** y **ErpSimulatorDockerDemo** dentro de Compose. `admin@portal.test` existe en ambos directorios con contraseñas independientes. La contraseña de la semilla local de Docker corresponde a la instalación de Docker.

Para verificar la conexión y solicitar una sincronización explícita desde PowerShell, mantén el ERP en marcha. Estos comandos reutilizan los binarios de Debug compilados por Visual Studio:

```powershell
dotnet run --project src/Portal.Web --no-build --no-launch-profile -- --environment Development --check-erp
dotnet run --project src/Portal.Web --no-build --no-launch-profile -- --environment Development --sync-catalog
```

Para arrancar desde PowerShell en lugar del IDE, ejecuta `.\IniciarPortal.cmd`. El iniciador compila en Debug y abre el portal cuando ambos servicios responden. Para pasar a F5, pulsa **Entrar** en la consola **PortalPedidos - Inicio conjunto** o cierra esa ventana. Así se liberan los puertos y las DLL de ambos proyectos. Si la sesión se inició en Visual Studio, utiliza **Depurar → Detener depuración** (`Mayús+F5`).

### Dónde consultar los equipos existentes

La muestra es opcional. Primero aplica las migraciones, inicia el simulador y sincroniza el catálogo. La carga admite Windows en `Development`, la base `PortalDb` y la URL exacta `https://localhost:7117/`. Para SQL Server acepta `localhost`, `.`, `(local)` o el nombre del equipo. Una instancia `(localdb)\NOMBRE` requiere autenticación integrada. En una copia nueva, abre **Equipos** para consultar el directorio vacío o prepara la muestra con el comando de esta sección.

La carga de Windows resuelve los equipos por código y las personas por correo en `PortalDb`. Tanto la carga local como la de Docker leen [las cinco definiciones comerciales](../src/Portal.Web/Development/commercial-teams.json). Cada instalación mantiene sus propias relaciones e identificadores.

| Instalación | Portal | ERP | Bases del portal y del ERP | Equipos en el directorio |
| --- | --- | --- | --- | ---: |
| Windows, perfil HTTPS | `localhost:7271` | `localhost:7117` | `localhost` · `PortalDb` y `ErpSimulatorDb`, esquema `dbo` | 5 |
| Docker, proyecto `portalpedidos-demo` | `localhost:8271` → `portal:8443` | `erp:8443` dentro de Compose | `sql:1433` · `PortalPedidosDockerDemo` y `ErpSimulatorDockerDemo`, esquema `dbo` | 5 |

Con el ERP de desarrollo en 7117 y desde la raíz de PortalPedidosWork, ejecuta en PowerShell:

```powershell
.\scripts\Cargar-DemoLocal.ps1
```

La carga aplica las migraciones locales, registra los roles y crea las cuentas y relaciones que faltan. **Roles y permisos → Cargos y áreas** muestra trece cargos con su función, fuente profesional y política de acceso. **Usuarios** muestra por separado el cargo vigente y los roles efectivos. La cuenta `vendedor@portal.test` forma parte de Costa Norte. `rev.sierra.a@portal.test` permite comprobar el alcance de un vendedor de la Sierra.

En **Integraciones → Atención operativa**, los cinco pedidos identificados como `WIN-ATN-01` a `05` tienen el envío automático en pausa. El clasificador utiliza la hora UTC actual también para estos pedidos. Al superar cinco minutos, el pendiente reciente pasa de **Seguimiento normal** a **Pendiente con demora**. Una recuperación manual del caso de revisión pasa primero a **Resultado ERP por confirmar** y deja su motivo en Auditoría. Para reconstruir solo estas muestras, conservando números de pedido e historial de recuperaciones, ejecuta:

```powershell
.\scripts\Cargar-DemoLocal.ps1 -SoloAtencion
```

La bandeja excluye los mensajes completados con éxito o rechazo. Para las operaciones abiertas aplica este orden:

| Prioridad | Pestaña | Condición del servicio |
| --- | --- | --- |
| 1 | Requiere revisión | `DeadLetter`. El detalle muestra el intento, el código y el fin del procesamiento. |
| 2 | Resultado ERP por confirmar | `Unknown`, incluso si su antigüedad supera cinco minutos. |
| 3 | Procesamiento con plazo vencido | `Processing` con concesión ausente o vencida. |
| 4 | Pendiente con demora | Otra operación abierta creada hace más de cinco minutos. |
| 5 | Seguimiento normal | Las demás operaciones abiertas. |

Los intentos y la próxima comprobación se muestran en el detalle. La prioridad se calcula con el estado, la concesión y la antigüedad del mensaje. El envío en pausa se limita a las cinco muestras marcadas en Outbox.

| Perfil | Acciones comprobables en el servidor | Alcance |
| --- | --- | --- |
| Cuenta autenticada | `GET /Catalog` | Catálogo compartido |
| Vendedor | `/MyPortfolio`, `/Orders/Create`, `/Orders/Edit`, `/Orders/Submit`, `/Orders/Cancel` | Pedidos propios y clientes elegibles |
| SupervisorComercial | `/Teams/Details`, `/TeamPortfolio`, `/Orders`, `POST /Teams/AddMember` y `RemoveMember` | Equipos supervisados y pedidos propios |
| GerenciaComercial | `GET /CompanyResults` | Totales por estado y moneda para toda la instalación |
| ConsultaPedidosPropios | `GET /Orders`, `/Orders/Details`, `/Orders/Print`, `/Orders/Export` | Titular del pedido |
| SeguimientoOperativo | `GET /Integration`, `/Integration/Attention`, `/Integration/Details` | Titular del pedido asociado |
| DiagnosticoERP | Mismas consultas del monitor | Toda la instalación |
| RecuperacionERP | Monitor, `GET /IntegrationRecovery/Index` y `POST /IntegrationRecovery/Confirm` | Mensajes elegibles. La confirmación exige motivo y versión vigente |
| Auditor | `GET /Audit`, `/Audit/Details` | Eventos e historial en lectura |
| Operador | Monitor, recuperación, auditoría y consulta de pedidos | Instalación |
| Administrador | `/Users/Create`, `/Users/Edit`, `/Users/Position`, `/Roles`, `/Roles/Positions`, `/Teams/Create` | Administración explícita del portal |

Las credenciales de las cuentas nuevas se guardan cifradas para el usuario de Windows en `%LOCALAPPDATA%\PortalPedidos\DemoWindows`. Para iniciar sesión con una cuenta de demostración desde el navegador, consulta su contraseña local en PowerShell. Usa `comercial.xml` para las cuentas `rev.*` y las cuentas `demo.*` de consulta, `recuperacion.xml` para `demo.recuperacion@portal.test` y `ti.xml` para `demo.ti@portal.test`.

```powershell
(Import-Clixml "$env:LOCALAPPDATA\PortalPedidos\DemoWindows\comercial.xml").GetNetworkCredential().Password
```

El SQL de Docker tiene su propio volumen `portalpedidos-demo_sql-data` y su puerto TCP es interno. Los códigos `REV-CENTRO`, `REV-COSTA`, `REV-ORIENTE`, `REV-SIERRA` y `REV-SUR` proceden del lote `REV-COM-1`. El script hizo el alta mediante el formulario de Equipos e incorporó dos vendedores por equipo. La auditoría registra cinco altas y diez incorporaciones. Para consultar el lote, abre **PortalPedidos - Docker**. [Preparación del lote](../docker/revision-comercial.py)

Los códigos `EQ-01`, `EQ-02` y `EQ-03` pertenecen a la muestra HTML de Lima, Sur y Norte. La migración de equipos creó las tablas. Las copias aisladas de prueba también tienen un juego propio con `supervisor1` y `supervisor2`. [Prototipo](../docs%20dise%C3%B1o%20nuevo/portalpedidos-ui/index.html) · [Migración](../src/Portal.Infrastructure/Persistence/Migrations/20261005191425_AddSalesTeams.cs) · [Datos de prueba de cartera](../docker/portfolio-fixture.sql)

### Pausa del depurador al cargar Clientes

El 7 de diciembre de 2026, Visual Studio se detuvo en `CustomerDirectoryQuery.SearchAsync` durante el conteo por estado. La petición era `GET /Customers`, con identificador `0HNQKKSCM6TLM:0000001D`. La pila mostraba `RelationalConnection.OpenInternalAsync` y `ExecuteReaderAsync`. En el flujo HTTP/2 29, Kestrel registró `RstStreamReceived` y `Aborted`. Su fuente de cancelación ya estaba activada. La excepción era `TaskCanceledException`, sin excepción interna.

MVC proporciona el token de la petición a `CustomersController.Index`. La acción lo pasa a `SearchAsync`, que lo entrega a `ToDictionaryAsync` y a la lectura de la página. Así, una petición cuya conexión se ha abandonado puede interrumpir el trabajo de EF. Para diagnosticar otra pausa, conserva el identificador de la petición, comprueba el estado del flujo en Kestrel y contrasta su resultado con el de la siguiente navegación en el navegador.

En la comprobación de cierre con Edge y la cuenta de administración de demostración, esperar la carga devolvió HTTP 200 y los diez códigos de C001 a C010. Al detener una segunda navegación ya recibida por Kestrel, Edge registró `net::ERR_ABORTED` y el servidor cerró esa petición con 499. La navegación vigente devolvió 200 y los mismos diez códigos. Si la respuesta ya está en tránsito, Kestrel también puede terminar con 200 aunque Edge haya descartado la página. La pila y el token de la pausa registrada corresponden a una cancelación de petición. No se observó un fallo SQL en la petición vigente.

En esta misma instalación, **Usuarios → Administrar usuario** permitió abrir **Finalizar asignación** y **Registrar cese** para una cuenta con cargo vigente y cerrar ambos formularios con el teclado. El navegador registró cero envíos en esos dos recorridos. Para confirmar un cese de prueba, utiliza cuentas sintéticas en una instalación aislada.

El 8 de diciembre se repitió el recorrido en 7271 con los binarios Release de la copia limpia de `56310f7`. Esperar a Clientes devolvió 200. Al interrumpir la segunda carga y abrir Equipos, el servidor cerró la petición abandonada con 499. Volver a Clientes devolvió 200 con C001–C010. Con la cuenta de Sur, Equipos mostró un equipo y la ficha propia abrió con 200. La ficha ajena devolvió 404 y Usuarios devolvió 403. [Resultados de validación](../docker/VALIDATION.md#cierre-del-8-de-diciembre-de-2026)

## Comprobar una suplencia

1. El valor predeterminado permite vender a cualquier cliente activo. Para probar la revocación en una instalación de desarrollo con cartera abierta, ejecuta este comando y reinicia el portal.

   ```powershell
   dotnet user-secrets set "CustomerPortfolio:Restricted" "true" --project src/Portal.Web
   ```

2. Como administrador, prepara un supervisor y dos cuentas activas con rol **Vendedor** en **Usuarios**. En **Equipos**, crea un equipo con ese supervisor e incorpora a ambos vendedores. En **Cartera comercial** (`/CustomerPortfolio`), abre un cliente activo y asígnale un responsable. En **Suplencias del cliente**, escribe el correo del otro vendedor, indica un motivo de 5 a 250 caracteres y elige fechas que incluyan hoy en Lima. Pulsa **Registrar suplencia**.
3. En otro perfil de navegador, entra como suplente. En **Mi cartera** (`/MyPortfolio`), abre la ficha del cliente y pulsa **Nuevo pedido**. Guarda dos líneas y pulsa **Revisar y enviar**. Deja abierta la confirmación. El supervisor del equipo puede consultar el mismo cliente en **Cartera del equipo** (`/TeamPortfolio`).
4. En la sesión administrativa, escribe un motivo y pulsa **Revocar suplencia**. Desde la confirmación que sigue abierta, el suplente marca la casilla y pulsa **Confirmar envío**. El servidor devuelve HTTP 409 y muestra **Editar borrador**. Al abrirlo, siguen las dos líneas y sus cantidades. La prueba automática de cartera contrasta además que el borrador tiene cero mensajes Outbox.
5. Si la restricción se activó solo para la prueba, elimina esa clave con `dotnet user-secrets remove "CustomerPortfolio:Restricted" --project src/Portal.Web` y reinicia el portal. El valor predeterminado es `false`.

El [informe de pruebas](../docker/VALIDATION.md) distingue la compilación en Windows del recorrido funcional ejecutado con Chromium sobre Docker. La instalación de Windows se verificó con el perfil HTTPS en 7271 y el simulador en 7117.
