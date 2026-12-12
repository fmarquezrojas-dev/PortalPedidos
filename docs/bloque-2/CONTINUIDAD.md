# Continuidad del Bloque 2

**Cierre del 12 de diciembre de 2026.** Fases 5 y 6 completadas. [Informe y veredicto](README.md) · [Resultados comparados](RENDIMIENTO-ANTES-DESPUES.md) · [Reproducción](REPRODUCIR.md). Las referencias a tareas en curso en las primeras entradas son históricas.

## Entrega de los bloques 1 y 2

La entrega integra la [línea base del Bloque 1](../performance/INFORME.md) y las mejoras del Bloque 2 sobre `fe07cdf` de `master`. Release compiló sin errores ni advertencias. Las notas sobre publicación pendiente describen el estado durante las mediciones previas.

Quedan pendientes la espera de Outbox, el umbral de edición incumplido, la validación con vendedores y la carga sostenida. El Bloque 3 sigue sin iniciar. Para repetir las pruebas, usar los [comandos de laboratorio](REPRODUCIR.md) en copias aisladas.

## 2026-12-12 · Inspección y mantenimiento

Se añadieron ESTADO-INICIAL, PLAN-IMPLEMENTACION y evidencia/nuget-antes.json. Los cambios de mantenimiento del Bloque 1 siguen presentes. Debug y Release sin errores ni advertencias, NuGet sin avisos directos ni transitivos, CatalogCheck aceptó dos fotos y rechazó diez. No se cambió ningún paquete. En curso la verificación de acceso en copia privada. Sigue la referencia automatizada.

## 2026-12-12 · Fase 0 verificada

El runtime ASP.NET Core, .NET e Identity efectivos del portal Docker son 10.0.16. tests/Bloque2/laboratorio.py y casos.py generan y verifican la copia sintética. Evidencia antes-acceso.json con alta temporal, inicio, cierre, tres denegaciones, bloqueo al quinto intento y cese con formulario abierto. Captura confirmó antiforgery, permisos y 409 de edición. Queda la suite completa con revocación de suplencias en ejecución paralela. No actualizar el runtime Windows de la instalación habitual.

## 2026-12-12 · Fase 1 y diagnóstico de transporte

Se añadieron casos.py, medir.py y lecturas.js. Evidencias antes-mvc, antes-repeticiones, antes-lineas, antes-escrituras, antes-base-k6-* y antes-grande. HTTP 200 sin alta y edición intacta hasta repetir. Faltante 409 con cero efectos. Tres lecturas actualizaron 510+530+530 filas cada una. Once comandos EF por edición con 1, 20 o 100 líneas. Dos fallos de 2.468.512 bytes clasificados erróneamente como conexión, excepción real ConfigurationLimitExceeded de .NET. El control de 1.755.082 bytes sí publicó las tres colecciones. Se mide k6 también sobre el control. La referencia está aislada en la copia indicada por artifacts/b2-local/antes. Retomar con el cliente de catálogo y las pruebas de límites de Contratos. No volver a sembrar esa copia.

## 2026-12-12 · Fase 1A

ErpSimulatorClient, CatalogReadStream, Program, CatalogSyncService y la sonda de performance/lab.py ahora cuentan bytes en streaming bajo 30 s. Contratos verificó límite exacto con y sin cabecera, exceso, longitud engañosa, interrupción, JSON, caída, timeout y cancelación. actualizar.py instaló el cliente en la copia de referencia. Importó 2.468.512 bytes con 5.000/10.000/10.000, pico registrado de 265.551.872 bytes al finalizar la lectura y persistencia. CATALOG_INVALID preservó el estado con 10.001 productos. Los seis perfiles k6 de referencia y dos calentamientos finalizaron en 0. Continúa disponibilidad y quedan pruebas de carrera, reversión y comparación final.

## 2026-12-12 · Fase 2

StockReading, OrderDraftService, OrderDraftContracts, OrderLineDto/OrderQuery, OrdersController, SubmitOrderViewModel, Create/Submit y create.js comparten vigencia y muestran la lectura por lote. actualizar.py disponibilidad preservó históricos. interfaz.py pasó las cuatro combinaciones de Chromium (1440/390, claro/oscuro), con teclado, edición sin red, agrupación, retiro, reapertura y bloqueo. El primer selector de prueba esperaba una fila ya agrupada y se corrigió. Evidencia disponibilidad-*. El diseño móvil mantiene el desplazamiento horizontal heredado, a mejorar en revisión. Suite inicial -Portfolio completada en artifacts/portalpedidos-capture-f59878eab168. Sigue prueba protegida por selección, migración aditiva de unidad y comparativa comercial.

## 2026-12-12 · Fase 3

Cambios en contratos, OrderDraftService, Web/Security/SelectionProof, controlador, vistas, JavaScript, CSS móvil, OrderQuery y CopyRejectedOrderService. Adaptados scripts MVC, revisión comercial y k6. RecordReviewedUnit añade UnitCode opcional en líneas sin inventar unidades antiguas. Release sin avisos, actualización en la copia con datos y huella histórica intacta. revision.py y la verificación adicional revision-ajeno.json confirmaron primera alta y edición, doble clic, prueba ausente, alterada, ajena, producto intercambiado, cliente y unidad cambiados, 3,9 vendibles como 3, aceptación de 32 a 34 para cinco unidades, dos faltantes, un inactivo y POST 409 sin aplicar precio. Capturas revision-revision-*. Próxima fase, comparar contenido y renovar la observación completa. Repetir los casos en la instalación final.

## 2026-12-12 · Fase 4 verificada

CatalogSyncService, CatalogSyncState, StockReading, ProductCatalogQuery, CustomerDirectoryQuery y CopyRejectedOrderService usan lectura global vinculada a la versión y al instante común de materialización. Migración VerifyFullCatalogRead aplicada sobre datos anteriores. Tras reconciliar, tres sincronizaciones de 25.000 filas guardaron solo el estado en seis comandos (upgrade-equivalente.json). sincronizacion.py demostró recuperación de registro ausente, lectura futura y vencida, orden temporal y de versión, foto incompleta, cambio sin versión, escritura simultánea en ERP, bloqueo concurrente y caída con antigüedad simulada de seis minutos seguida de recuperación real (antes-atomicidad.json). Contratos verificó los extremos exactos con reloj controlado. La copia antes queda detenida. Siguiente paso, comparación fresca despues y suite -Portfolio en curso en portalpedidos-capture-869013e67fc3.

## 2026-12-12 · Fase 5, validaciones y regresiones

La comparación con la misma semilla, el acceso y la suite de cartera concluyeron. Se cotejaron los JSON y CSV guardados después de la entrada anterior. La copia de comparación terminó con 49 pedidos, 34 mensajes y 34 recibos, un rechazo esperado y cero discrepancias. Los contenedores de la serie mixta interrumpida se detuvieron tras conciliar 590 pedidos. Se excluyó esa serie por faltar el informe de la tercera ronda.

En una instalación nueva se repitió el calentamiento y tres rondas Baseline con cinco sesiones y 60 s, semilla 2027. El resumen mixto registró 90 confirmaciones de 90 altas medidas, cero fallos inesperados y 592 pedidos conciliados con históricos y calentamiento. El p95 hasta decisión alcanzó 9.092 ms en la última ronda. La espera hasta iniciar el intento se midió por separado. Outbox se mantuvo intacto.

Se añadió regresiones.py para comprobar los POST de un formulario abierto y distinguir cero, fracción, ausencia, vencimiento, cliente inactivo, unidad histórica y precio modificado. También se validaron un segundo cambio antes de aceptar, doble envío con el saldo exacto y la vuelta a la reconciliación completa. El laboratorio adicional recuperó la lectura tras reiniciar el ERP. Chromium repitió las cuatro combinaciones de captura y las ocho de edición y confirmación. Las comprobaciones funcionales coincidieron con las anteriores. Hubo 13 pedidos y dos confirmaciones en este clon, sin duplicados ni diferencias de stock.

## 2026-12-12 · Fase 6, cierre con limitaciones

Debug y Release sin avisos ni errores. CatalogCheck, Contratos, compilación de RevisionComercial y auditoría NuGet completados. El verificador de evidencia y git diff --check pasaron. Se añadieron los comandos para repetir en laboratorios con identificadores nuevos y conservar las series previas. Quedan fuera la validación con vendedores reales, la certificación de carga sostenida y el análisis de la espera de Outbox. No hay pruebas en ejecución. Se detuvieron únicamente los proyectos de prueba, se conservaron sus volúmenes y se comprobó que la demo habitual seguía detenida. Sin commit, publicación, PR ni inicio del bloque 3.
