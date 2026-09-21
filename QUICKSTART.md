# Inicio rápido

## Instalar y abrir

En Windows, el instalador publicado incluye Python. Ejecutarlo y abrir el
acceso directo de Solutec Image Manager. Sus datos se guardan en
`%LOCALAPPDATA%\SolutecImageManager`. Un instalador anterior no incorpora
correcciones del repositorio hasta que se reconstruya y publique.

Para ejecutar desde código se necesita Python 3.11 o superior. En la carpeta
del proyecto ejecutar `install.bat` y luego `run.bat` en Windows; en macOS/Linux,
`bash install.sh` y `bash run.sh`. Los scripts usan un entorno virtual `venv`.
Abrir [la aplicación local](http://localhost:8501).

## Preparar los productos

Usar `Google Sheets > Sincronizar output_csv` o configurar `PRODUCTOS_FILE`
en `.env` con un CSV local. La sincronización guarda un snapshot CSV del
catálogo. Ver [README.md](README.md) para configurar credenciales.

Un CSV local debe identificar SKU y producto. Para que un producto aparezca
en la cola debe informar stock positivo y no tener asignada la foto principal.
Un stock vacío o desconocido no demuestra disponibilidad. Revisar también
las columnas de fotos y miniatura para no tratar imágenes existentes como faltantes.

## Preparar una imagen

1. Elegir `Cola de trabajo` y seleccionar el producto por SKU.
2. Revisar o editar el término de búsqueda. Buscar online, subir un archivo,
   pegar una URL directa o elegir una imagen de Drive si está configurado.
3. En un candidato, pulsar `Usar como 1`, `2`, `3` o `4`: abre el editor.
4. Revisar modelo, imagen, tamaño y posición. Pulsar `Guardar como N` para
   crear el JPEG. Elegir un candidato por sí solo no guarda una imagen.
5. Al guardar la variante 1 se genera también `SKU_mini.jpg` desde la
   composición principal. Las variantes 2–4 son adicionales.
6. Si el archivo ya existe, revisar la confirmación de sobrescritura. Cancelar
   conserva el archivo anterior.

Los nombres son `SKU_1.jpg` a `SKU_4.jpg` y `SKU_mini.jpg`. Por defecto las
variantes miden 1000 × 1000 píxeles y la miniatura 300 × 300; se configuran con
`CANVAS_SIZE` y `MINI_SIZE`. La proporción del producto se conserva.

`Guardar producto` conserva la búsqueda editada y los candidatos; no aprueba
la imagen que siga abierta en el editor.

## Subir y registrar el trabajo

Cuando estén la principal y la miniatura, marcar `Listo FileZilla`, subir los
JPEG manualmente y después pulsar `Confirmar subido`. Generar y revisar los
CSV auxiliares para `output_csv` y `data_map_1`.

Si hay credenciales de escritura, el panel de Sheets permite preparar una
vista previa y aplicar las celdas revisadas de `output_csv`. `data_map_1` se
entrega como CSV; generar ese archivo no actualiza la hoja. Si la vista previa
queda desactualizada, volver a prepararla antes de aplicar.

## Estados y respaldo

`Pendientes` considera stock, fotos asignadas en el catálogo e imágenes
locales. `Cola de trabajo` se basa en stock y foto principal del catálogo;
puede seguir mostrando trabajo preparado localmente hasta actualizar y
sincronizar Sheets. El archivo `pendientes.csv` usa el estado pendiente.

SQLite (`data/solutec.db`) guarda el workflow, la búsqueda guardada y la
auditoría. Los JPEG de `output/imagenes_aprobadas/` son el inventario físico.
Los JSON de caché y candidatos son auxiliares; un JSON antiguo de estado se
conserva como entrada de migración y no reemplaza SQLite.

Antes de mover o reinstalar, cerrar la app y respaldar catálogo, `.env`,
`data/` y `output/`. No borrar JSON ni respaldos `.corrupt` para resolver un
error. Consultar [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

La evidencia de pruebas y los límites pendientes están en
[la auditoría vigente](docs/AUDIT_2026-09-07.md).
