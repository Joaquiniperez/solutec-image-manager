# Modulos Principales

## app.py

Interfaz principal. Debe contener la menor logica de negocio posible. Orquesta:

- seleccion de producto;
- busqueda/importacion;
- previsualizacion;
- acciones de workflow;
- exportes.

## src/product_loader.py

Responsable de leer CSV y normalizar columnas.

Campos normalizados principales:

- `SKU`
- `PRODUCTO`
- `BUSQUEDA`
- `GTIN`
- `STOCK`
- `MINIATURA_ORIG`
- `IMAGEN_1_ORIG` a `IMAGEN_4_ORIG`

## src/workflow.py

Reglas de negocio puras:

- nombres esperados;
- inventario de archivos;
- estado de imagenes;
- estado visible;
- export `output_csv`;
- export `data_map_1`.

## src/storage.py

Persistencia local en JSON. Mantiene:

- imagenes detectadas;
- workflow status;
- flags de FileZilla y Sheets;
- notas;
- fechas.

## src/audit.py

Log de auditoria append-only. No debe editar registros viejos.

## src/image_processing.py

Procesamiento de imagenes con Pillow. Mantiene producto sin deformar en canvas blanco.

## src/search_ddg.py

Busqueda asistida. No actualiza estado ni guarda imagenes: solo devuelve candidatos.

## Integracion Google Sheets futura

Crear un modulo separado `src/google_sheets_service.py` cuando se habilite escritura directa.

Reglas:

- credenciales por `.env`;
- identificar columnas por nombre;
- leer metadata antes de escribir;
- mostrar vista previa;
- escribir solo filas seleccionadas;
- registrar auditoria.
