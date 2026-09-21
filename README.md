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
- Guarda workflow, búsqueda editada e historial auditable en SQLite (`data/solutec.db`).
  El catálogo operativo se carga desde el CSV configurado, snapshot de Sheets o
  entrada local; SQLite conserva una copia parcial de sus campos.
- Importa el estado JSON antiguo solo para SKUs ausentes en SQLite y preserva
  el archivo original. JSON ya no es autoridad del workflow.
- Permite marcar productos como listos para FileZilla y confirmados como subidos.
- Genera CSV auxiliares para `output_csv` y `data_map_1`.
- Permite previsualizar las celdas exactas antes de actualizar `output_csv`; detecta
  cambios concurrentes y no sobrescribe contenido sin confirmación.

## Decision de tamanos

Por defecto, las variantes 1–4 se generan en `1000x1000` y la miniatura en
`300x300`. `CANVAS_SIZE` y `MINI_SIZE` controlan esos tamaños.

Aunque `data_map_1` diga `Foto 1 (1200x1200)`, se mantiene `1000x1000` internamente porque:

- ya es suficiente para ecommerce y web;
- reduce peso de archivos;
- coincide con el flujo existente del proyecto;
- evita reprocesar assets historicos.

Si el ecommerce exige `1200x1200`, se puede cambiar `CANVAS_SIZE=1200` en `.env`.

## Instalacion en Windows

### Instalador recomendado

Ejecutar `SolutecImageManager-Setup-1.1.8.exe`. No requiere Python. Crea un
acceso directo y guarda los archivos de trabajo en:

```text
%LOCALAPPDATA%\SolutecImageManager
```

Ese instalador publicado no incorpora las correcciones posteriores del
repositorio hasta que se reconstruya y publique una nueva versión. Consultar
la auditoría vigente para distinguir código verificado y artefacto distribuido.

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

4. Instalar dependencias de desarrollo y pruebas:

```powershell
python -m pip install -r requirements-dev.txt
```

5. Copiar configuracion:

```powershell
Copy-Item .env.example .env
```

6. Ejecutar:

```powershell
streamlit run app.py
```

Abrir: http://localhost:8501. Para ejecutar sin herramientas de desarrollo,
usar `requirements-lock.txt`; `requirements.txt` enumera las dependencias directas.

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
11. Generar y revisar los CSV para `output_csv` y `data_map_1`.
12. Si configuraste credenciales de escritura, abrir `Actualizar Google Sheets
    (con vista previa)`, pulsar `Preparar vista previa`, revisar SKU/celdas y
    pulsar `Aplicar cambios mostrados`. La escritura directa es sobre `output_csv`;
    `data_map_1` se entrega como CSV para revisión.

`Usar como N` abre el editor; el JPEG se crea al pulsar `Guardar como N`.
`Guardar producto` conserva la búsqueda editada y candidatos, no aprueba una
imagen que siga en previsualización. Confirmar una sobrescritura reemplaza la
variante elegida; cancelar conserva el archivo anterior.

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

- `pendiente`: producto disponible sin imágenes locales ni asignadas en el
  catálogo y sin un estado de trabajo más avanzado.
- `sin_stock`: no tiene imágenes y el catálogo informa stock no disponible.
- `parcial`: hay alguna imagen, pero no el conjunto principal + miniatura.
- `imagenes_generadas`: principal y miniatura presentes, localmente o en el
  catálogo. Esto no acredita una subida nueva por FileZilla.
- `listo_filezilla`: operador marco que puede subirse.
- `subido_filezilla`: operador confirmo subida manual.
- `actualizado_output_csv`: se aplicaron cambios mediante el panel Sheets.
- `mapeado_data_map_1`: estado previsto para el mapeo posterior; generar un CSV
  no actualiza esa hoja ni confirma el mapeo automáticamente.
- `error`: requiere revision manual.

`Cola de trabajo` se basa en el catálogo: stock disponible y foto principal sin
asignar. Puede seguir incluyendo trabajo preparado localmente hasta actualizar
Sheets y volver a sincronizar. `Pendientes` tiene en cuenta también las imágenes
ya preparadas. Con stock numérico, disponible significa `> 0`; un valor de
stock vacío o desconocido no acredita disponibilidad. Completar ese dato antes
de usar un CSV local como lista operativa.

## Verificacion

```powershell
python -m pytest
python test_app.py
python scripts\smoke_pipeline.py
python -m pip check
```

## Construir el instalador

Requiere Python e Inno Setup 6:

```powershell
.\build_installer.ps1
```

El script instala `requirements-build.txt`, verifica dependencias y ejecuta
pytest y el smoke test antes de compilar. Se detiene ante fallos y comprueba que
se generaron artefactos nuevos. La versión se toma de `src/__init__.py` y debe
coincidir con el instalador. Construir no publica una release en GitHub.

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
mismo procesamiento de imágenes. Aplica esperas y reintentos acotados para
fallos transitorios; los errores de permisos requieren revisar la configuración.

Pulsar `Buscar archivos en Drive` y luego `Cargar previsualizaciones de esta
página`. Cada página contiene hasta cuatro archivos; cambiar de página permite
revisar los restantes. La carga es explícita para evitar descargas al operar
otras pestañas.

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
  modificó la celda, la identidad de la fila o la estructura desde la lectura.

Antes de mover o reinstalar, cerrar la app y respaldar el catálogo, `.env`,
`data/` y `output/`. Conservar los JSON legacy y cualquier respaldo `.corrupt`;
no borrarlos como método de recuperación. Las credenciales permanecen en su
ubicación privada. La evidencia de verificación vigente está en
[`docs/AUDIT_2026-09-07.md`](docs/AUDIT_2026-09-07.md).

## Seguridad operativa

La carga por FileZilla sigue siendo deliberadamente manual. Las escrituras en
Sheets solo se habilitan para productos confirmados como subidos. La guía PDF
entregada contiene credenciales visibles: deben rotarse y administrarse con un
gestor de secretos; no fueron copiadas al proyecto.
