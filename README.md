# Solutec Image Manager

Aplicacion local para preparar, revisar y documentar imagenes de productos antes de subirlas manualmente por FileZilla y actualizar las hojas `output_csv` y `data_map_1`.

La herramienta esta pensada para que la pueda usar cualquier operador en una PC de trabajo, sin tocar codigo.

## Que hace

- Lee `output_csv` directamente con Google Sheets API o desde un CSV local.
- Detecta productos con `Stock Web > 0` y `Foto 1 (1200x1200)` vacía, según la guía operativa.
- Permite buscar imagenes en internet, pegar URL o cargar archivos locales.
- Obliga a revisar y aprobar manualmente antes de guardar.
- Procesa imagenes en canvas cuadrado sin deformar el producto.
- Genera:
  - `SKU_1.jpg`
  - `SKU_2.jpg`
  - `SKU_3.jpg`
  - `SKU_4.jpg`
  - `SKU_mini.jpg`
- Persiste catálogo e historial auditable en SQLite (`data/solutec.db`) y conserva
  compatibilidad con el estado JSON de versiones anteriores.
- Permite marcar productos como listos para FileZilla y confirmados como subidos.
- Genera CSV auxiliares para `output_csv` y `data_map_1`.
- Permite previsualizar las celdas exactas antes de actualizar `output_csv`; detecta
  cambios concurrentes y no sobrescribe contenido sin confirmación.

## Decision de tamanos

La app genera imagen principal en `1000x1000` y miniatura en `300x300`.

Aunque `data_map_1` diga `Foto 1 (1200x1200)`, se mantiene `1000x1000` internamente porque:

- ya es suficiente para ecommerce y web;
- reduce peso de archivos;
- coincide con el flujo existente del proyecto;
- evita reprocesar assets historicos.

Si el ecommerce exige `1200x1200`, se puede cambiar `CANVAS_SIZE=1200` en `.env`.

## Instalacion en Windows

### Instalador recomendado

Ejecutar `SolutecImageManager-Setup-1.1.7.exe`. No requiere Python. Crea un
acceso directo y guarda los archivos de trabajo en:

```text
%LOCALAPPDATA%\SolutecImageManager
```

Al abrirse por primera vez descarga automáticamente la hoja pública
`output_csv`. La escritura en Sheets continúa deshabilitada hasta configurar
una cuenta de servicio.

### Instalación para desarrollo

1. Instalar Python 3.11 o superior.
2. Abrir PowerShell en la carpeta del proyecto.
3. Crear entorno virtual:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

4. Instalar dependencias:

```powershell
python -m pip install -r requirements.txt
```

5. Copiar configuracion:

```powershell
Copy-Item .env.example .env
```

6. Ejecutar:

```powershell
streamlit run app.py
```

Abrir: http://localhost:8501

## Configuracion

Editar `.env`:

```env
DATA_DIR=data
OUTPUT_DIR=output
PRODUCTOS_FILE=productos.csv
CANVAS_SIZE=1000
MINI_SIZE=300
```

Para modo local, exportar `output_csv` como CSV y configurar:

```env
PRODUCTOS_FILE=output_csv.csv
```

## Google Sheets API

1. Crear un proyecto en Google Cloud y habilitar Google Sheets API.
2. Crear una cuenta de servicio y descargar su JSON en una carpeta privada,
   fuera del proyecto.
3. Compartir la planilla con el email de la cuenta de servicio como editor.
4. Copiar `.env.example` a `.env` y completar
   `GOOGLE_APPLICATION_CREDENTIALS`.
5. Reiniciar la aplicación y usar `Google Sheets > Sincronizar output_csv`.

La aplicación nunca almacena el JSON de credenciales. `.gitignore` excluye
`.env`, credenciales y datos operativos.

## Flujo de uso

1. Abrir la app.
2. En la barra lateral elegir `Cola de trabajo`.
3. Seleccionar producto.
4. Buscar imagenes, pegar URL o subir archivo local.
5. Revisar previsualizacion.
6. Guardar como imagen `1`, `2`, `3` o `4`.
7. La miniatura se genera automaticamente al guardar `SKU_1.jpg`.
8. Cuando existan `SKU_1.jpg` y `SKU_mini.jpg`, marcar `Listo FileZilla`.
9. Subir manualmente por FileZilla.
10. Confirmar `Subido FileZilla`.
11. Generar CSV para `output_csv` y `data_map_1`.

## Archivos generados

```text
output/imagenes_aprobadas/
  SKU_1.jpg
  SKU_2.jpg
  SKU_3.jpg
  SKU_4.jpg
  SKU_mini.jpg

output/output_csv_updates.csv
output/data_map_1_ready.csv
output/pendientes.csv
data/solutec.db
data/cache_busquedas.json
data/candidatos.json
```

## Estados

- `pendiente`: no hay imagenes locales.
- `parcial`: hay alguna imagen, pero falta `SKU_1.jpg` o `SKU_mini.jpg`.
- `imagenes_generadas`: existen `SKU_1.jpg` y `SKU_mini.jpg`.
- `listo_filezilla`: operador marco que puede subirse.
- `subido_filezilla`: operador confirmo subida manual.
- `actualizado_output_csv`: reservado para integracion directa futura.
- `mapeado_data_map_1`: reservado para integracion directa futura.
- `error`: requiere revision manual.

## Verificacion

```powershell
python -m pytest
python test_app.py
```

## Construir el instalador

Requiere Python e Inno Setup 6:

```powershell
.\build_installer.ps1
```

El script ejecuta pytest y el smoke test integral antes de compilar. El
resultado actual queda en `release\SolutecImageManager-Setup-1.1.7.exe`.

## Google Drive

Para habilitar la pestaña de imágenes existentes en Drive:

1. Habilitar Google Drive API en el mismo proyecto de Google Cloud.
2. Compartir la carpeta de imágenes con el email de la cuenta de servicio.
3. Configurar en `.env`:

```env
GOOGLE_APPLICATION_CREDENTIALS=C:\ruta\privada\service-account.json
GOOGLE_DRIVE_FOLDER_ID=ID_DE_LA_CARPETA
```

La integración es de solo lectura. Lista imágenes con paginación, busca por
SKU o nombre y descarga el archivo mediante la API antes de pasarlo por el
mismo procesamiento de imágenes.

## Prueba integral sin interfaz

```powershell
python scripts\smoke_pipeline.py
```

## Problemas comunes

- Si no abre Streamlit: ejecutar `python -m streamlit run app.py`.
- Si no aparecen productos: revisar `PRODUCTOS_FILE` en `.env`.
- Si el CSV real tiene otros nombres de columnas: revisar `src/product_loader.py`, se detectan aliases por nombre.
- Si DuckDuckGo no devuelve buenos resultados: editar manualmente la busqueda o usar URL/archivo local.
- Si Sheets indica conflicto: volver a generar la vista previa; otra persona o proceso
  modificó esa celda desde la lectura.

## Seguridad operativa

La carga por FileZilla sigue siendo deliberadamente manual. Las escrituras en
Sheets solo se habilitan para productos confirmados como subidos. La guía PDF
entregada contiene credenciales visibles: deben rotarse y administrarse con un
gestor de secretos; no fueron copiadas al proyecto.
