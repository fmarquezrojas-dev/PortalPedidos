# Referencia aprobada de PortalPedidos

Abre `index.html` en el navegador. Incluye la fuente, los iconos, los once módulos y los datos de ejemplo. Puedes navegar, cambiar de tema y probar filtros sin instalar paquetes ni iniciar el portal real.

## Qué archivo consultar

| Para decidir | Consulta |
| --- | --- |
| Qué aspecto tiene una vista y cómo responde al interactuar | [Prototipo aprobado](index.html) |
| Valores exactos, estados, puntos de corte y orden de las reglas | [CSS legible](estilos/referencia.css) |
| Tipografía e iconos utilizados | [DM Sans variable](estilos/dm-sans.woff2) y [símbolos SVG de Lucide](estilos/iconos.svg). Las licencias están en `estilos/licencias/`. |
| Qué pedirle al agente de código | [Instrucción de implementación](IMPLEMENTAR.md) |

El HTML es la copia de referencia. El CSS separado conserva sus reglas en el mismo orden y referencia la copia local de la fuente. Para encontrar los iconos busca el identificador `i-…` usado por cada elemento `<use>` del prototipo.

## Comparación visual

Capturas del HTML aprobado en Chromium, a escala 1, zoom 100 % y con DM Sans cargada. El ancho y el alto indicados corresponden al área de contenido del navegador en píxeles CSS.

| Vista | Tamaño | Qué comparar |
| --- | --- | --- |
| [Auditoría en escritorio](capturas/auditoria-escritorio.png) | 1440 × 900 | Menú, cabecera, título, indicadores, pestañas y densidad de la tabla |
| [Auditoría en pantalla ancha](capturas/auditoria-ancha.png) | 1920 × 960 | Ancho de la barra lateral, márgenes y altura de las filas |
| [Auditoría en móvil](capturas/auditoria-movil.png) | 390 × 844 | Menú contraído, operación y estado visibles, detalle accesible |
| [Auditoría en modo noche](capturas/auditoria-noche.png) | 1440 × 900 | Superficies, bordes, texto y estados |
| [Filtros abiertos](capturas/auditoria-filtros.png) | 1440 × 900 | Panel lateral, fechas, acción y seguimiento |
| [Detalle de un error](capturas/auditoria-detalle.png) | 1440 × 900 | Pestaña Errores, evento Fallo de comunicación, detalle y actividad vinculada |
| [Pedidos](capturas/pedidos.png) y [Clientes](capturas/clientes.png) | 1440 × 900 | Reutilización de la jerarquía, acciones y estructura de listado |

### Valores medidos en Auditoría

Estos tamaños se leyeron del navegador con una raíz de 16 px. Para implementar, conserva las unidades, los selectores y las consultas de medios de `referencia.css`.

| Elemento | Selector | Ancho 1440 px | Ancho 390 px |
| --- | --- | --- | --- |
| Título del módulo | `.hero h1` | 44.64px · peso 715 | 32px · peso 715 |
| Enunciado | `.hero p` | 17px · peso 400 | 15.2px · peso 400 |
| Título del listado | `.list-heading h2` | 24px · peso 720 | 22px · peso 720 |
| Nombre de la operación | `.cell-main strong` | 16px · peso 650 | 15.28px · peso 650 |
| Referencia secundaria | `.secondary-line` | 13px · peso 400 | 13px · peso 400 |

En la hoja de estilos, `:root` y `:root[data-theme=dark]` definen los colores de cada tema. Busca `.button`, `.primary`, `.secondary` y `:focus-visible` para los botones, `.tablebox` para el desplazamiento y `dialog` para los paneles. Las variables `--fast` y `--slide` valen 140 ms y 210 ms. La regla `prefers-reduced-motion` desactiva las animaciones y transiciones.

## Uso en el proyecto real

El repositorio de la aplicación define los campos, los permisos, las rutas y los estados disponibles. Los ocho eventos iniciales, las personas, los correos y las operaciones en memoria del HTML sirven para reproducir las pantallas. Usa los valores reales del sistema al implementar. Si una pantalla necesita un control de negocio adicional, conserva su función y documenta cómo lo acomodaste en el diseño.

Para comprobar Auditoría, filtra por un error, abre su detalle, ciérralo con Escape y comprueba que se conservan el filtro y el foco. Comprueba también búsqueda sin coincidencias, filtros por fecha, modo noche y navegación móvil.

Para que otros colaboradores reciban la misma referencia, incluye `docs/portalpedidos-ui/` en el control de versiones del proyecto. Si el equipo usa un `AGENTS.md` en la raíz, puede añadir esta línea junto a sus pautas de interfaz.

> Para cambios de interfaz en PortalPedidos, consulta primero `docs/portalpedidos-ui/LEEME.md` y compara el resultado con el prototipo y las capturas del módulo correspondiente.
