# Arquitectura

Última actualización: 2026-07-09.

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
- `src/database.py`: catálogo, workflow y auditoría SQLite.
- `src/storage.py`: fachada de workflow y cachés auxiliares.
- `src/workflow.py`: reglas puras, nombres, estados y exportaciones.

## Fuente de verdad

SQLite (`data/solutec.db`) es la única fuente de verdad del catálogo, workflow
y auditoría. En el primer inicio importa una sola vez el antiguo
`estado_imagenes.json`. Los JPEG físicos mandan al reconstruir el inventario.

`cache_busquedas.json` y `candidatos.json` son cachés, no estado crítico. Se
escriben mediante archivo temporal, `fsync` y `os.replace`.

## Rendimiento

Cada rerun construye un índice de estados con una única pasada sobre los SKUs y
el filesystem. Los filtros, contadores y exportables reutilizan ese índice. El
listado de Drive usa `st.cache_data(ttl=90)`.

## Integraciones

Sheets permite lectura pública y escritura autenticada con vista previa y
control de cambios concurrentes. Drive reutiliza la misma cuenta de servicio
con alcance `drive.readonly`; nunca copia ni registra el JSON de credenciales.

## Imágenes

La principal se compone a 1000x1000 sobre fondo blanco, preservando proporción.
La miniatura 300x300 es un resize directo de esa composición para evitar doble
margen. Se corrige orientación EXIF, se limita la descarga a 20 MB y se guardan
archivos mediante reemplazo atómico.

## Deploy

`build_installer.ps1` verifica Python, ejecuta pytest y el smoke test integral,
compila con PyInstaller y genera el instalador con Inno Setup. Datos, outputs,
credenciales y pytest no se incorporan al ejecutable.
