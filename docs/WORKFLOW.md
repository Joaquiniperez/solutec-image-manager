# Flujo operativo

## 1. Preparar el catálogo

Sincronizar `output_csv` desde el panel Google Sheets o exportarlo como CSV
y configurar su ruta con `PRODUCTOS_FILE` en `.env`. Sheets requiere la
configuración descrita en [README.md](../README.md); la lectura deja un
snapshot CSV local y no guarda el JSON de credenciales.

El cargador reconoce aliases de SKU, nombre, stock, fotos y miniatura. Si no
encuentra una columna SKU, el formato `output_csv` usa la primera columna como
identificador. Los SKU duplicados se rechazan para evitar asignaciones
ambiguas. Revisar los encabezados y el catálogo antes de comenzar.

`Cola de trabajo` incluye productos con stock positivo y foto principal sin
asignar. El stock vacío o desconocido no acredita disponibilidad. `Pendientes`
también considera imágenes locales y workflow; trabajo preparado puede seguir
en la cola hasta actualizar y sincronizar el catálogo.

## 2. Buscar y revisar

Elegir el producto y verificar SKU, nombre y término de búsqueda. Se puede
buscar online, subir archivo, pegar URL directa o usar Drive configurado.
Los resultados oficiales se priorizan cuando están disponibles; comprobar
siempre modelo, marca y especificaciones.

Las previsualizaciones remotas se descargan en Python y se sirven localmente.
Si falla una descarga, revisar `Abrir fuente` o elegir otra entrada. Drive es
de solo lectura y su listado está paginado; no sube ni modifica archivos.

En la pestaña Drive, pulsar `Buscar archivos en Drive`, elegir una página y
`Cargar previsualizaciones de esta página`. Se muestran hasta cuatro por página;
las demás se conservan disponibles al cambiar de página. Otras interacciones
no disparan descargas de Drive. Una preview fallida muestra un aviso.

## 3. Aprobar y guardar

1. Pulsar `Usar como 1`, `2`, `3` o `4` para abrir el editor del SKU elegido.
2. Ajustar ocupación y posición, revisando el canvas final.
3. Pulsar `Guardar como N`. Solo este guardado aprobado crea el JPEG.
4. Si existe la variante, revisar y confirmar la sobrescritura o cancelar
   para conservar el archivo anterior.

Las variantes son `SKU_1.jpg` (principal), `SKU_2.jpg`, `SKU_3.jpg` y
`SKU_4.jpg` (adicionales). Guardar la principal genera `SKU_mini.jpg` mediante
un resize directo de la composición, sin reaplicar escala ni márgenes.

Por defecto se usan 1000 × 1000 píxeles y miniatura de 300 × 300. `CANVAS_SIZE`
y `MINI_SIZE` permiten cambiarlos; el texto de las columnas de Sheets no
modifica esas dimensiones. EXIF se corrige y la proporción se conserva sobre
fondo blanco.

`Guardar producto` conserva búsqueda editada y candidatos. No sustituye el
botón de guardado del editor ni aprueba la imagen en previsualización.

## 4. Preparar y confirmar la subida

Con `SKU_1.jpg` y `SKU_mini.jpg` locales el conjunto alcanza
`imagenes_generadas` y permite marcar `Listo FileZilla`. Verificar las
variantes adicionales necesarias para el producto.

Subir los JPEG manualmente con FileZilla. Volver a la app y pulsar
`Confirmar subido` solo después de verificar la carga. Tener imágenes ya
asignadas en Sheets no acredita una subida nueva desde esta PC.

## 5. Actualizar el catálogo

Para trabajo confirmado como subido, `Generar CSV para output_csv y data_map_1`
produce `output/output_csv_updates.csv` y `output/data_map_1_ready.csv`.
Revisarlos antes de aplicarlos.

Si hay credenciales de escritura, abrir el panel `Actualizar Google Sheets
(con vista previa)`, preparar y revisar la vista previa y pulsar
`Aplicar cambios mostrados`. Se revalidan SKU, encabezados y contenido; si
cambiaron, volver a preparar la vista previa. La escritura directa es sobre
`output_csv`; generar el CSV de `data_map_1` no actualiza esa hoja ni confirma
el estado de mapeo automáticamente.

La app también comprueba que los archivos locales y el destino coincidan con
la vista previa. Solo marca como actualizados los SKU de las celdas escritas.

Sincronizar de nuevo para reflejar las imágenes asignadas en el catálogo.
`pendientes.csv` se genera desde el estado pendiente y no acredita una subida.

## 6. Conservar el trabajo

SQLite (`data/solutec.db`) guarda workflow, búsqueda guardada y auditoría;
el CSV es el catálogo operativo y los JPEG el inventario físico. JSON conserva
cachés, candidatos y entradas legacy, sin ser otra autoridad de workflow.

Cerrar la app antes de respaldar o mover catálogo, `.env`, `data/` y `output/`.
Preservar JSON legacy y `.corrupt`; ante datos divergentes decidir la
recuperación antes de modificar la base. Consultar
[TROUBLESHOOTING.md](../TROUBLESHOOTING.md).

## Criterios de revisión visual

Aceptar imágenes del modelo correcto, nítidas, proporcionadas y con fondo
apropiado. Rechazar capturas, logos aislados, fotografías ajenas al producto
o contenido indebido. Una fuente oficial o un puntaje alto no reemplazan esa
revisión. Usar un archivo local si la búsqueda no ofrece una imagen adecuada.
