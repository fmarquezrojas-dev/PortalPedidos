# Historial de cambios

## 2026-12-12

### Bloque 1 · Rendimiento y mantenimiento

- Se incorporaron escenarios de Grafana k6 con datos sintéticos en Docker Compose, conciliación de pedidos, recibos y reservas, y un flujo manual de GitHub Actions.
- Se actualizaron EF Core e Identity para EF Core a 10.0.16 y se reforzó la validación de catálogos vacíos, códigos y fechas.
- Se midieron por separado el encolado y la decisión del ERP. La [línea base](docs/performance/BASELINE.md) y el [informe](docs/performance/INFORME.md) conservan los resultados y los umbrales incumplidos.

### Bloque 2 · Inventario y pedidos

- La captura muestra existencias y la hora de la lectura. Permite guardar faltantes y reúne los cambios de precio y productos por corregir antes del envío.
- Se corrigió el rechazo del primer guardado tras una reserva de otro producto. Se comprobó la protección frente a ediciones simultáneas, envíos duplicados y competencia por las últimas unidades.
- El cliente ERP admite lecturas de hasta 4 MiB. La sincronización comprueba la integridad del catálogo y evita reescribir los datos equivalentes.
- Se añadieron las migraciones `RecordReviewedUnit` y `VerifyFullCatalogRead`, métricas de pedidos y pruebas de contratos, concurrencia e interfaz.

[Pruebas de aceptación](docs/bloque-2/README.md) · [Comparación de rendimiento](docs/bloque-2/RENDIMIENTO-ANTES-DESPUES.md) · [Pendientes](docs/bloque-2/CONTINUIDAD.md)
