# Flujo Operativo

## 1. Preparar lista de trabajo

Opcion actual recomendada:

1. Abrir Google Sheets `scripts web`.
2. Ir a `output_csv`.
3. Exportar como CSV.
4. Guardarlo en la carpeta del proyecto.
5. Configurar `.env`:

```env
PRODUCTOS_FILE=output_csv.csv
```

La app detecta:

- SKU desde la primera columna si no encuentra columna `SKU`;
- nombre desde `NOMBRE DEL PRODUCTO`;
- stock desde columnas tipo `STOCK` o `STOCK DISPONIBLE`;
- miniatura desde columnas tipo `MINIATURA`.

## 2. Trabajar productos pendientes

En la app:

1. Elegir filtro `Cola de trabajo`.
2. Seleccionar producto.
3. Revisar SKU, nombre y busqueda sugerida.
4. Buscar imagenes o importar manualmente.

## 3. Aprobar imagenes

Cada imagen debe revisarse visualmente.

Opciones:

- Buscar online.
- Pegar URL directa.
- Subir archivo local.

Variantes:

- `sku_1`: imagen principal.
- `sku_2`, `sku_3`, `sku_4`: adicionales.
- `mini`: se genera automaticamente desde `sku_1`.

## 4. Preparar subida

Cuando existan:

- `SKU_1.jpg`
- `SKU_mini.jpg`

El producto queda en estado `imagenes_generadas`.

Luego marcar:

```text
Listo FileZilla
```

## 5. Subir por FileZilla

La app no sube por FTP por seguridad.

El operador:

1. Abre carpeta local desde la app.
2. Sube archivos por FileZilla.
3. Vuelve a la app.
4. Marca `Confirmar subido`.

## 6. Generar datos para Sheets

Cuando haya productos `subido_filezilla`, usar:

```text
Generar CSV para output_csv y data_map_1
```

Se generan:

```text
output/output_csv_updates.csv
output/data_map_1_ready.csv
```

Estos archivos se revisan antes de copiar/pegar o automatizar escritura directa.

## 7. Criterios de calidad de imagen

Aceptar imagenes que:

- muestren claramente el producto;
- tengan fondo limpio o ecommerce;
- no esten deformadas;
- tengan resolucion suficiente;
- no sean capturas, logos, iconos ni fotos con manos/personas salvo que sea inevitable.

Rechazar imagenes dudosas y usar carga manual si la busqueda automatica no sirve.
