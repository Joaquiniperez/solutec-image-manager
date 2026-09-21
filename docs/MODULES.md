# Módulos

- `database.py`: autoridad transaccional del workflow/auditoría; copia parcial
  del catálogo y migración legacy que preserva SQLite existente y el JSON fuente.
- `storage.py`: API compatible para workflow SQLite y cachés JSON atómicos.
- `image_processing.py`: descarga limitada con reintentos, EXIF y composición.
- `search_ddg.py`: consultas con backoff, SafeSearch, moderación y relevancia por
  marca/modelo/especificaciones; priorización por hostname oficial real.
- `official_sources.py`: extracción acotada a la galería Raptor, originales y
  manejo de fallos por ficha. No toma recomendaciones como fotos del producto.
- `google_sheets.py`: snapshot del catálogo y cambios con vista previa; revalida
  SKU, encabezados y contenido antes de escribir en `output_csv`.
- `google_drive.py`: listado paginado, matching y descarga autenticada.
- `product_loader.py`: CSV normalizado por aliases y validación de SKU único;
  origen operativo del catálogo, stock e imágenes ya asignadas.
- `workflow.py`: estados, nombres e informes CSV.

La UI no debe escribir directamente archivos de estado ni ejecutar SQL.
Los JPEG son la autoridad del inventario físico; `session_state` mantiene solo
interacción transitoria y no reemplaza el guardado explícito. Los JSON de caché
y candidatos son auxiliares. Comandos y reglas vigentes: `AGENTS.md` y
`docs/AUDIT_2026-09-07.md`.
