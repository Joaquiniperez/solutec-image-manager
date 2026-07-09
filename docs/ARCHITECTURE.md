# Arquitectura

## Decisión

Aplicación web local con Streamlit y Python. Es adecuada para una única PC de
operación, ofrece previsualización rica de imágenes y evita instalar un backend
y frontend separados. La lógica queda fuera de la UI para que una futura API o
aplicación de escritorio pueda reutilizarla.

## Capas

- `app.py`: presentación y orquestación de casos de uso.
- `src/product_loader.py`: adaptación de columnas de `output_csv`.
- `src/google_sheets.py`: gateway de Google Sheets, dry-run y escritura optimista.
- `src/image_processing.py`: validación, canvas cuadrado y salida JPEG.
- `src/search_ddg.py`: búsqueda asistida y ranking; nunca aprueba automáticamente.
- `src/database.py`: SQLite transaccional y auditoría.
- `src/storage.py`: compatibilidad/migración gradual del estado JSON existente.
- `src/workflow.py`: nombres, inventario, estados y exportaciones.

## Datos y seguridad

SQLite usa WAL, claves foráneas y transacciones. Las credenciales viven fuera
del repositorio y su ruta se carga desde `.env`. La escritura en Sheets usa una
vista previa: antes de aplicar se vuelve a comprobar el valor original para
evitar pisar cambios concurrentes.

## Tamaños

Se usa 1000x1000 para la principal porque la guía operativa lo define
explícitamente. El encabezado histórico `Foto 1 (1200x1200)` se conserva por
compatibilidad de esquema. La miniatura es 300x300. Ambas son JPEG RGB sobre
canvas blanco, sin deformación.

## Fases implementadas

1. Adaptador de catálogo y cola de pendientes.
2. Búsqueda/importación y revisión humana.
3. Procesamiento y nombres deterministas.
4. Estados, SQLite y auditoría.
5. Sincronización y dry-run de Google Sheets.
6. Pruebas automatizadas y documentación.

## Stack elegido

Se mantiene Streamlit porque resuelve bien este caso:

- app local usable desde navegador;
- instalacion simple en Windows;
- no requiere servidor externo;
- permite iterar rapido con UI visual;
- suficiente para un flujo asistido y manual.

No se eligio React/FastAPI/Electron en esta fase porque aumentaria instalacion, empaquetado y mantenimiento sin aportar valor inmediato al operador.

## Capas

```text
app.py
  UI Streamlit y orquestacion

src/product_loader.py
  Lectura de CSV de demo o export de output_csv
  Normalizacion de columnas

src/search_ddg.py
  Busqueda asistida de imagenes en internet

src/image_processing.py
  Descarga, validacion, canvas cuadrado, JPG y miniatura

src/storage.py
  Estado persistente local en JSON
  Sincronizacion con archivos fisicos

src/workflow.py
  Reglas de negocio:
  estados, nombres de archivos, exports para Sheets

src/audit.py
  Historial append-only en JSONL
```

## Fuente de verdad

Para imagenes, la fuente de verdad son los archivos en:

```text
output/imagenes_aprobadas
```

El JSON local guarda estado operativo y metadatos, pero si hay conflicto con archivos fisicos, gana el archivo fisico.

## Estados

El sistema separa:

- estado fisico de imagenes;
- estado operativo del flujo.

Ejemplo:

```json
{
  "sku_1": "ABC_1.jpg",
  "mini": "ABC_mini.jpg",
  "status": "imagenes_generadas",
  "workflow_status": "subido_filezilla",
  "filezilla_uploaded": true
}
```

## Google Sheets

Fase actual:

- lectura mediante CSV exportado;
- escritura mediante CSV generado para revision manual.

Fase futura:

- lectura directa con Google Sheets API;
- vista previa de cambios;
- escritura solo en filas/celdas seleccionadas;
- modo dry-run antes de modificar el Sheet.

## Procesamiento de imagenes

El pipeline:

1. Descargar o abrir imagen.
2. Validar tamano minimo.
3. Convertir a RGB.
4. Crear canvas blanco cuadrado.
5. Escalar sin deformar.
6. Permitir ajuste de escala y offset.
7. Guardar JPG.
8. Si se guarda `sku_1`, crear `SKU_mini.jpg`.

## Auditoria

Toda accion importante se registra en:

```text
data/audit_log.jsonl
```

Formato:

```json
{"timestamp":"...","action":"save_image","sku":"ABC","details":{"variant":"sku_1"}}
```
