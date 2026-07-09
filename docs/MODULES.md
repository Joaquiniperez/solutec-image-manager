# Módulos

- `database.py`: persistencia transaccional y migración one-shot desde JSON.
- `storage.py`: API compatible para workflow SQLite y cachés JSON atómicos.
- `image_processing.py`: descarga limitada con reintentos, EXIF y composición.
- `search_ddg.py`: consultas con backoff y ranking.
- `google_sheets.py`: sincronización y cambios con control optimista.
- `google_drive.py`: listado paginado, matching y descarga autenticada.
- `product_loader.py`: CSV normalizado por aliases.
- `workflow.py`: estados, nombres e informes CSV.

La UI no debe escribir directamente archivos de estado ni ejecutar SQL.
