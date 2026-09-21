# Solución de problemas

Antes de modificar datos, cerrar la app y respaldar catálogo, `.env`, `data/`
y `output/`. En la aplicación instalada están bajo
`%LOCALAPPDATA%\SolutecImageManager`; desde código las rutas dependen de `.env`.
Conservar los JSON legacy y los respaldos `.corrupt`.

## Python o Streamlit no se encuentran

El instalador Windows incluye Python. Los scripts `install.bat` / `install.sh`
corresponden a la ejecución desde código y requieren Python 3.11 o superior.
Si Windows muestra el acceso a Microsoft Store en vez de una versión al
ejecutar `python --version`, corregir esa instalación o usar el instalador
empaquetado de la app.

Para desarrollo, en la carpeta del proyecto y con el entorno virtual activo:

```powershell
python --version
python -m pip install -r requirements-dev.txt
python -m pip check
python -m streamlit run app.py
```

Para uso desde código sin herramientas de prueba, `install.bat` instala
`requirements-lock.txt` y `run.bat` usa el Python de `venv`. En macOS/Linux usar
los scripts `.sh`. No actualizar paquetes individuales como primera solución:
puede producir un entorno distinto al conjunto fijado en el proyecto.

## No aparecen productos o la cola no coincide

Revisar `PRODUCTOS_FILE`, los encabezados del CSV y el mensaje de carga de la
app. El catálogo necesita SKU y nombre; los SKU duplicados se rechazan para
evitar guardar imágenes o escribir en una fila equivocada.

`Cola de trabajo` incluye stock positivo y foto principal sin asignar en el
catálogo. Un stock vacío o desconocido no se considera disponible.
`Pendientes` además tiene en cuenta las imágenes locales y el workflow. Un
producto con imágenes ya preparadas puede seguir en la cola hasta actualizar
y sincronizar Sheets. Revisar que se detecten las columnas de imágenes y que
el CSV sea el snapshot esperado antes de preparar nuevos archivos.

Si la información remota cambió, usar `Sincronizar output_csv`. Si faltan
permisos, revisar configuración y acceso de la cuenta de servicio; no vaciar
SQLite para forzar una recarga.

## La búsqueda o previsualización falla

La búsqueda depende de servicios externos y puede fallar o devolver pocos
candidatos. Revisar marca, modelo y especificaciones del término. Se priorizan
fuentes oficiales conocidas cuando se encuentran resultados; no se garantiza
que todos los fabricantes publiquen galerías accesibles o indexadas.

Las miniaturas se descargan desde Python. Si aparece `No se pudo cargar la
previsualización`, usar `Abrir fuente` para revisar la página o elegir otra
fuente. Una URL puede expirar, bloquear descargas, exceder el límite de tamaño
o devolver HTML en lugar de una imagen. Se puede subir un archivo local o
pegar una URL directa JPG, PNG o WebP.

No deshabilitar SafeSearch ni quitar la moderación para obtener más resultados.
Revisar visualmente cada candidato y rechazar productos distintos aunque su
título parezca correcto. Para informar un falso positivo o contenido indebido,
guardar término, SKU y URL de origen sin volver a aprobar la imagen.

## Elegí una imagen pero no aparece guardada

`Usar como N` abre la previsualización. Ajustar la composición y pulsar
`Guardar como N` para generar el JPEG. `Guardar producto` conserva búsqueda
y candidatos, pero no aprueba la imagen abierta en el editor.

Comprobar el SKU activo, el mensaje de guardado y
`output/imagenes_aprobadas/SKU_N.jpg`. Si el archivo ya existe, hay que confirmar
la sobrescritura; cancelar mantiene el anterior. Guardar la variante 1 crea
también `SKU_mini.jpg`. La miniatura no se elige como una quinta imagen
independiente en la grilla.

Si el guardado falla, revisar espacio libre y permisos en las rutas
configuradas. Usar una carpeta propia con permisos de escritura; no es
necesario ejecutar toda la app como administrador. No eliminar datos para
resolver un error de permisos.

## Tamaño o calidad inesperados

Por defecto las variantes 1–4 tienen 1000 × 1000 píxeles, la miniatura 300 × 300
y la calidad JPEG es 92. Se configuran con `CANVAS_SIZE`, `MINI_SIZE` y
`JPEG_QUALITY`. El nombre de una columna que mencione 1200 × 1200 no cambia
estos ajustes.

Las dimensiones aceptan enteros entre 1 y 10000; JPEG_QUALITY entre 1 y 100.
Una variable vacía usa el valor por defecto. Si el valor es inválido, la app
muestra qué variable corregir y detiene las operaciones hasta reiniciar.

La composición conserva proporción y utiliza fondo blanco. Una imagen con
pocos píxeles no gana detalle por guardarse en un canvas grande. Buscar una
fuente mejor y ajustar su ocupación y posición en el editor. Si se rechaza por
tamaño mínimo, revisar ambas dimensiones de la fuente; el mínimo por defecto
es 300 píxeles por lado. Las imágenes grandes se reducen, sujetas a los límites
de descarga y decodificación. La miniatura se obtiene de la composición
principal ya guardada, sin volver a aplicar sus márgenes.

## Drive no carga o responde lentamente

Revisar que Google Drive API esté habilitada, que `GOOGLE_DRIVE_FOLDER_ID`
corresponda a la carpeta deseada y que esté compartida con la cuenta de servicio.
La app pide acceso de solo lectura. Una carpeta con muchas imágenes requiere
varias páginas; el listado tiene caché temporal.

Primero pulsar `Buscar archivos en Drive`; después cargar las previsualizaciones
de la página elegida. Se descargan hasta cuatro a la vez y se mantienen en
la sesión para evitar repetir la descarga en otras interacciones.

La integración limita las esperas de red y reintenta fallos transitorios. Si
se informa un error, revisar conexión/permisos y volver a solicitar el listado.
Una credencial rechazada o una carpeta sin permiso no se resuelve aumentando
los reintentos. Evitar insistir con clics mientras una petición está en curso.

## Sheets informa un conflicto

Volver a preparar la vista previa y revisar SKU, encabezados y valores. La app
rechaza una escritura si la fila, las columnas o su contenido cambiaron desde
la lectura. La confirmación de sobrescritura no autoriza a escribir sobre una
fila que ahora pertenece a otro SKU.

La escritura directa actualiza `output_csv`. Exportar `data_map_1_ready.csv`
no modifica `data_map_1`; ese archivo se revisa y aplica mediante el flujo
operativo correspondiente.

## JSON corrupto, migración o estado perdido

SQLite (`data/solutec.db`) es la autoridad del workflow y la auditoría.
`estado_imagenes.json` es una entrada legacy: se importan únicamente SKUs sin
workflow existente en SQLite y se preserva el original. Un archivo ilegible
no debe considerarse una migración exitosa.

No borrar `estado_imagenes.json`, `candidatos.json`, cachés ni respaldos
`.corrupt`. Conservar una copia y revisar el error antes de restaurar un
archivo válido. Los cachés no sustituyen el workflow. Si hay discrepancias
entre un respaldo SQLite y datos legacy, decidir qué datos deben prevalecer
antes de una intervención manual.

Los JPEG son el inventario físico: comprobarlos además de la base. Restaurar
solo SQLite no recupera archivos de imagen borrados. Un error de integridad
de base requiere diagnóstico sobre una copia, no borrar la base y reiniciar.

## Verificación y reporte

En un entorno de desarrollo con datos de prueba:

```powershell
python -m pytest -q
python test_app.py
python scripts\smoke_pipeline.py
python -m pip check
```

Para observar un caso desde código, ejecutar
`python -m streamlit run app.py --logger.level=debug`. La terminal muestra
errores Python; la consola del navegador muestra errores del cliente.
Un import exitoso o una respuesta HTTP 200 no prueban todo el flujo de trabajo.

Al reportar un problema incluir versión de la app, si se ejecuta instalada o
desde código, pasos, mensaje exacto, SKU afectado y encabezados relevantes del
CSV. Ocultar credenciales y datos privados. Consultar
[la auditoría vigente](docs/AUDIT_2026-09-07.md) para la evidencia de verificación
y los límites pendientes.
