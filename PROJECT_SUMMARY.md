# Resumen del proyecto

Solutec Image Manager es una aplicación local Python/Streamlit para preparar
imágenes de productos y registrar su carga. El operador revisa y aprueba cada
imagen; la subida con FileZilla es manual.

## Alcance existente

- Catálogo desde CSV local o snapshot sincronizado de `output_csv` en Sheets.
- Cola según stock disponible y foto principal faltante en el catálogo;
  estado pendiente que también considera archivos locales y workflow.
- Búsqueda con SafeSearch, moderación, relevancia y prioridad a fuentes
  oficiales conocidas. La galería Raptor tiene extracción específica.
- Entrada por búsqueda, archivo local, URL directa y Google Drive de solo lectura.
- Editor con composición proporcional sobre fondo blanco y aprobación manual.
- Cuatro variantes JPEG `SKU_1.jpg` a `SKU_4.jpg`; miniatura `SKU_mini.jpg`
  derivada de la composición principal al guardar la variante 1.
- Workflow FileZilla, exportación CSV y escritura en `output_csv` con vista
  previa y control de cambios concurrentes. `data_map_1` se entrega como CSV.
- Empaquetado Windows con PyInstaller e Inno Setup; el instalador incluye Python.

## Arquitectura y datos

| Componente | Responsabilidad |
| --- | --- |
| `app.py` | Interfaz e interacción por SKU; aprobación y confirmaciones |
| `config.py` | Rutas, tamaños y calidad de imagen |
| `src/product_loader.py` | Normalizar el catálogo y validar identidades |
| `src/database.py` | SQLite: workflow, búsqueda guardada y auditoría |
| `src/storage.py` | Fachada del workflow e I/O de cachés auxiliares |
| `src/workflow.py` | Reglas de estado, nombres y exportaciones |
| `src/search_ddg.py`, `src/official_sources.py` | Descubrimiento y filtrado de candidatos |
| `src/image_processing.py` | Descarga, EXIF, composición, JPEG y miniatura |
| `src/google_sheets.py`, `src/google_drive.py` | Integraciones remotas acotadas |

SQLite en `data/solutec.db` es la autoridad de workflow y auditoría. El CSV
configurado es el catálogo operativo; la tabla SQLite de productos conserva
solo una copia parcial. Los JPEG determinan el inventario físico local y las
columnas del catálogo indican imágenes asignadas externamente.

`session_state` conserva la interacción transitoria; seleccionar una imagen
no la guarda. Los JSON de caché y candidatos son auxiliares. El JSON antiguo
de estado se conserva como entrada de migración para SKUs sin workflow en
SQLite, sin sobrescribir decisiones ya persistidas.

## Flujo operativo

Seleccionar producto, obtener un candidato y pulsar `Usar como N` para abrir
el editor. Tras revisar, `Guardar como N` crea el JPEG; guardar la variante 1
crea además la miniatura. Las salidas por defecto son 1000 × 1000 y 300 × 300.
`Guardar producto` conserva la búsqueda y candidatos, no aprueba una imagen.

Con principal y miniatura locales se puede marcar `Listo FileZilla`; después
de la subida manual, `Confirmar subido`. Revisar los exportables o preparar y
aplicar la vista previa de `output_csv`. Un cambio remoto de identidad o
contenido obliga a reconstruir esa vista previa.

La detección de fuentes oficiales depende de los sitios y buscadores;
los resultados siempre requieren revisión humana. La moderación de metadatos
no es una clasificación visual infalible.

## Instalación y verificación

La versión de código se declara en `src/__init__.py`. Las versiones fijadas
de ejecución están en `requirements-lock.txt`; dependencias directas en
`requirements.txt`, herramientas de pruebas en `requirements-dev.txt` y de
empaquetado en `requirements-build.txt`.

Para desarrollo con Python 3.11+, seguir [README.md](README.md). Las
comprobaciones principales son:

```powershell
python -m pytest -q
python test_app.py
python scripts\smoke_pipeline.py
python -m pip check
```

`build_installer.ps1` ejecuta verificaciones antes de empaquetar y debe abortar
si fallan. Construir un instalador no publica una release. Un instalador
existente no incorpora los cambios del código hasta reconstruirse.

La evidencia y las limitaciones verificadas se mantienen en
[la auditoría vigente](docs/AUDIT_2026-09-07.md). Los informes históricos no
certifican el estado actual. Consultar [arquitectura](docs/ARCHITECTURE.md),
[flujo operativo](docs/WORKFLOW.md) y [solución de problemas](TROUBLESHOOTING.md)
para el uso y mantenimiento.
