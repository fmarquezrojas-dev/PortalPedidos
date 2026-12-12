# Entorno y auditoría del Bloque 1

## Punto de partida

Inspección del 11 de diciembre de 2026 y mediciones del 12, hora de Lima (UTC−5). Rama local `entrega/captura-atencion-cartera`, HEAD `fb7c9fdaf6978809b5b3308c20571ef0e37735ab`. El árbol tenía `bloque_1.md` sin seguimiento y `src/Portal.Web/Program.cs` modificado. Ambos tenían el mismo SHA-256 `F6DE7E8540FE519CFC64350F7107E01777E53BE958066BA985E20434F71BE598`. Se conservó el original en la raíz y una segunda copia en `artifacts/b1-local/Program.cs.original`. Se recuperó el punto de entrada C# de HEAD. El directorio de trabajo carecía de AGENTS.md aplicable.

| Componente | Observación |
|---|---|
| Host | Windows 11 Pro x64 10.0.26300, i5-14400F, 16 procesadores lógicos. 15,85 GiB de RAM, unos 2,46 GiB libres al inicio. C con unos 306 GiB disponibles. |
| SDK y runtime locales | SDK 10.0.403, MSBuild 18.9.15, .NET y ASP.NET Core 10.0.14. También SDK 8.0.428 y runtime 8.0.34. Sin global.json. |
| Herramientas | Windows PowerShell 5.1.26100.10248, Python 3.13.17, Playwright 1.56.0 y Chromium headless. |
| SQL habitual | SQL Server 16.0.1230.4 local y SQLEXPRESS activos. PortalDb y ErpSimulatorDb en la instancia predeterminada. |
| Docker | Desktop 4.98.0, Engine 29.9.2, Compose 5.6.1, Linux amd64, 16 CPU y 7,68 GiB disponibles para la VM. |
| Medición | Release, imágenes SDK y ASP.NET 10.0-noble, runtime 10.0.16 en contenedor. SQL Server 2022 Developer CU22 Ubuntu 22.04, 16.0.4225.2. k6 2.4.0 linux/amd64, commit dd9395906d, imagen fijada por digest en lab.py. |

El perfil **Portal completo** de Visual Studio inicia ambos servicios con HTTPS. En la inspección estaban ocupados 7271/5145 (portal), 7117/5129 (ERP) y 1433 (SQL). El lanzador Windows compila Debug y utiliza la configuración de usuario. La demo Docker habitual, detenida, reserva 8271 en loopback cuando arranca. Se revisaron los perfiles, los nombres de variables de sesión y .env sin volcar secretos. Las compilaciones locales usaron `--artifacts-path` para evitar colisiones con archivos cargados por el IDE. [Inicio en Visual Studio](../VISUAL-STUDIO.md) · [Demo habitual](../../docker/README.md)

## Arquitectura evaluada

Portal.Web aloja MVC/Razor, Identity y los dos trabajadores. Portal.Application define contratos y DTO. Portal.Domain contiene entidades y estados. Portal.Infrastructure implementa EF, consultas, cartera, integración y cliente HTTPS. ErpSimulator.Api tiene otro contexto, catálogo, comprobaciones de idempotencia y recibos. La solución incluye esos cinco proyectos. Los ensayos HTTP y de navegador viven en docker y el control de catálogo se ejecuta por separado.

La confirmación guarda pedido, historial, auditoría y mensaje dentro de una transacción. El trabajador obtiene un ámbito por mensaje, sale de la transacción antes de llamar al ERP y valida la concesión al finalizar. El simulador usa aislamiento Serializable y un bloqueo exclusivo de recepción. Antes de reservar comprueba clave, referencia y hash. La reserva y el recibo se confirman juntos. Se revisaron las nueve migraciones del portal y dos del ERP, sus restricciones de importes y estados, rowversion, índices únicos por pedido, clave y referencia, y asignación comercial activa.

Los trabajadores propagan cancelación, separan los fallos recuperables y crean ámbitos independientes. El fallo de sincronización usa otro contexto. El directorio proyecta la elegibilidad en la consulta paginada. Los listados filtran en SQL con proyecciones y AsNoTracking. Dashboard calcula totales y últimos diez pedidos sobre la misma visibilidad. OrderQuery pagina y separa líneas e historial. IntegrationMonitorQuery agrupa y pagina por categoría. ProductCatalogQuery calcula disponibilidad y consulta vigencia. Se repiten reglas de validación de URL y clave en los clientes de catálogo y pedidos. Cualquier unificación requiere conservar sus límites distintos de 2 MiB y 64 KiB, respectivamente.

## Mantenimiento

Antes del parche, Debug y Release registraron 0 errores y 12 advertencias por configuración, contando repeticiones del restaurador. Cuatro CS8602 procedían de las líneas 55, 56, 83 y 112. Fail lanza siempre ErpClientException con código CATALOG_INVALID. Se añadió DoesNotReturn y se retiraron seis supresiones redundantes. La validación rechaza colecciones ausentes, elementos nulos, catálogo vacío, duplicados, existencias huérfanas y exceso de tamaño. [Contrato de nulabilidad de C#](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/attributes/nullable-analysis)

El 8 de diciembre Microsoft publicó .NET 10.0.16. La línea 10 LTS tiene soporte hasta el 14 de noviembre de 2028. EF Core 10 corresponde a net10.0 y su tabla de planificación indica noviembre de 2028. La máquina mantiene su runtime 10.0.14. Las versiones compartidas del host requieren mantenimiento independiente de los paquetes del proyecto. [Política de Microsoft](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core) · [Versiones de EF Core](https://learn.microsoft.com/en-us/ef/core/what-is-new/)

| Componente | Antes | Medido | Motivo |
|---|---|---|---|
| Microsoft.AspNetCore.Identity.EntityFrameworkCore y Extensions.Identity.Core | 10.0.12 | 10.0.16 | Corrección de NU1902 y NU1903. [GHSA-47j5-f64q-w7xc](https://github.com/advisories/GHSA-47j5-f64q-w7xc) · [GHSA-fq9x-gv3c-8fxr](https://github.com/advisories/GHSA-fq9x-gv3c-8fxr) |
| EF Core SqlServer, Design y Tools | 10.0.12 | 10.0.16 | Coherencia con la dependencia relacional de Identity y paridad de diseño y runtime. [Identity en NuGet](https://www.nuget.org/packages/Microsoft.AspNetCore.Identity.EntityFrameworkCore/10.0.16) · [Proveedor SQL](https://www.nuget.org/packages/Microsoft.EntityFrameworkCore.SqlServer/10.0.16) |
| SqlClient y SNI runtime transitivos | 6.1.6 / 6.0.2 | 6.1.8 / 6.0.3 | Resolución del proveedor. También cambian componentes Extensions y criptografía ASP.NET a 10.0.16 y tres dependencias de sistema 9.0.11 a 9.0.21. |
| System.Security.Cryptography.Pkcs | 10.0.13 | 10.0.13 | El análisis posterior carece de avisos para esta versión. Hay parche 10.0.16 disponible. |

Se consultaron NuGet.org y el origen local. Antes y después se resolvieron 68 identificadores únicos, cinco directos. Los afectados pasaron de dos a cero. La consulta de paquetes marcados obsoletos devolvió cero. La consulta de parches pendientes pasó de 48 a 20 identificadores. El inventario local incluye los JSON pre/post en `artifacts/b1-local`. Esta línea base incorpora el cambio de proveedor. Las cifras históricas de [VALIDATION](../../docker/VALIDATION.md) pertenecen a otros datos y binarios. Una migración de versión principal exigiría su propio análisis de incompatibilidades. [CLI de paquetes](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-package-list)

El flujo capture.yml utiliza Ubuntu 24.04, .NET 10.0.x y Python 3.13. Sus acciones antiguas requieren seguimiento de la transición de Node 20 a 24. El flujo manual de rendimiento utiliza acciones con Node 24, permisos de lectura y 25 minutos de límite. La ejecución en runners alojados queda pendiente de autorización. [Transición de GitHub Actions](https://github.blog/changelog/2025-09-19-deprecation-of-node-20-on-github-actions-runners/) · [GitHub Actions](https://docs.github.com/en/actions)

El [inventario reducido](nuget.csv) conserva el alcance, versiones resueltas y parches disponibles para cada paquete.

## Aislamiento

Cada ejecución copia fuentes y archivos de construcción a una ruta temporal nueva, crea una subred interna libre entre las redes de Docker, dos volúmenes con etiqueta de pertenencia y un SQL privado. Compose elimina los puertos publicados mediante !reset. El generador solo apunta a https://portal:8443 desde esa red. El inicializador genera CA, certificados, claves y credenciales locales. k6 recibe el certificado público y la credencial de la semilla mediante montajes de solo lectura. Identity, roles, HTTPS, antiforgery, cookies Secure y autorización permanecen activos. [Compose y combinación de archivos](https://docs.docker.com/reference/compose-file/merge/) · [SQL Server en contenedor](https://learn.microsoft.com/en-us/sql/linux/quickstart-install-connect-docker?view=sql-server-ver16)

DockerDemo.Configure exige Development, ejecución en contenedor y destino exacto sql,1433. Por ello el laboratorio usa Release con entorno ASP.NET Development y conserva los nombres internos PortalPedidosDockerDemo y ErpSimulatorDockerDemo en una instancia física independiente. Se reutiliza la credencial SQL de administración sintética del inicializador. Las diferencias frente a producción incluyen esa cuenta, el entorno, instrumentación, red local, simulador, cartera abierta, recursos compartidos y almacenamiento de Docker Desktop. Las mediciones representan esta instalación.
