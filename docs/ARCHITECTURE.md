# Arquitectura

Última actualización: 2026-09-15.

## Diseño

Aplicación web local con Streamlit y Python, empaquetada para Windows con
PyInstaller e Inno Setup. La interfaz orquesta módulos independientes:

- `app.py`: presentación y casos de uso.
- `config.py`: rutas y configuración del entorno.
- `src/product_loader.py`: adaptación de columnas de `output_csv`.
- `src/google_sheets.py`: lectura, dry-run y escritura optimista.
- `src/google_drive.py`: imágenes Drive de solo lectura, paginadas.
- `src/search_ddg.py`: búsqueda asistida y ranking.
- `src/image_processing.py`: validación, EXIF, canvas y JPEG.
- `src/database.py`: workflow, auditoría y copia parcial del catálogo en SQLite.
- `src/storage.py`: fachada de workflow y cachés auxiliares.
- `src/workflow.py`: reglas puras, nombres, estados y exportaciones.

## Fuente de verdad

SQLite (`data/solutec.db`) es la autoridad de workflow, búsqueda guardada e
historial de auditoría. El catálogo operativo se carga desde `PRODUCTOS_FILE`:
es una entrada local o un snapshot CSV sincronizado desde Sheets. La tabla
`products` es una copia parcial, no reemplaza las columnas de imágenes del CSV.

Los JPEG físicos determinan el inventario local; las columnas del catálogo
indican imágenes ya asignadas en Sheets. Tener una asignación externa no prueba
que exista un JPEG local ni habilita por sí solo una nueva subida.

La migración de `estado_imagenes.json` es transaccional: importa solo SKUs sin
workflow en SQLite, conserva el original y marca éxito al finalizar. Un JSON
ilegible no se marca como migrado y puede recuperarse/reintentarse.

`cache_busquedas.json` guarda resultados reutilizables versionados;
`candidatos.json` guarda candidatos por SKU. Son auxiliares, no otra autoridad
del workflow; preservarlos al respaldar. Se escriben mediante temporal, `fsync`
y `os.replace`. `session_state` contiene widgets, preview y resultados de la
sesión: seleccionar una imagen no equivale a guardarla.

## Rendimiento

Cada rerun construye un índice de estados con una única pasada sobre los SKUs y
el filesystem. Los filtros, contadores y exportables reutilizan ese índice. El
listado de Drive usa `st.cache_data(ttl=90)`.

## Integraciones

Sheets permite lectura pública y escritura autenticada con vista previa y
control de cambios concurrentes. Drive reutiliza la misma cuenta de servicio
con alcance `drive.readonly`; nunca copia ni registra el JSON de credenciales.
Las peticiones Drive tienen timeout y reintentos limitados ante fallos
transitorios; los errores permanentes se comunican al operador.
La vista previa Sheets debe aplicarse sobre el mismo SKU, encabezados y valores
leídos. Ante cambios se exige reconstruir la vista previa. No es una transacción
distribuida: una edición remota posterior a la última lectura no puede bloquearse
atómicamente mediante esta API.

## Imágenes

Las variantes 1–4 se componen sobre fondo blanco, preservando proporción, a
`CANVAS_SIZE` (1000 por defecto). Tras aprobación manual, guardar la variante 1
genera también la miniatura `MINI_SIZE` (300 por defecto), un resize directo de
la composición. Se corrige EXIF y se limita la descarga a 50.000.000 bytes;
Pillow también limita los píxeles. Los JPEG se reemplazan atómicamente.
La previsualización de candidatos se descarga en Python y se sirve localmente.

## Deploy

`requirements.txt` enumera dependencias directas; `requirements-lock.txt` fija
runtime y transitivas. Desarrollo usa `requirements-dev.txt`; empaquetado usa
`requirements-build.txt`. `build_installer.ps1` verifica Python/versiones,
instala dependencias, ejecuta `pip check`, pytest y smoke, y compila con
PyInstaller/Inno Setup. Aborta ante fallos y valida los nuevos artefactos antes
de publicar el archivo local en `release/`. Datos, outputs, credenciales y
pytest no se incorporan al ejecutable. El instalador existente no incorpora
cambios del código hasta reconstruirlo.
