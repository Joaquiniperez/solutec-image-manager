# GUÍA RÁPIDA DE INICIO

## ⚡ Primeros Pasos (5 minutos)

### Paso 1: Instalación (2 minutos)

**Windows:**
```bash
# Haz doble clic en install.bat
# O ejecuta en terminal:
install.bat
```

**macOS/Linux:**
```bash
bash install.sh
```

### Paso 2: Ejecutar la App (1 minuto)

**Windows:**
```bash
# Haz doble clic en run.bat
# O ejecuta:
run.bat
```

**macOS/Linux:**
```bash
bash run.sh
```

Se abrirá en: http://localhost:8501

### Paso 3: Cargar Productos (2 minutos)

1. El archivo `productos.csv` ya tiene datos de ejemplo
2. Si quieres usar otros productos:
   - Abre `productos.csv` con Excel o cualquier editor
   - Reemplaza los datos
   - Formato: `SKU,PRODUCTO,BUSQUEDA`
   - Guarda como CSV (importante)

---

## 🎯 Flujo de Trabajo Básico

### Para cada producto:

1. **Selecciona un producto** en el panel izquierdo (⏳ Pendientes)

2. **Busca imágenes:**
   - Usa el término sugerido en "Búsqueda"
   - O escribe uno personalizado
   - Haz clic en "🔍 Buscar imágenes"

3. **Selecciona una imagen:**
   - Click en una imagen de la grilla
   - Elige variante: 1️⃣ 2️⃣ 3️⃣
   - Se procesa y guarda automáticamente

4. **Repite** para 2-3 variantes (opcional)

5. **Listo:** Se marca como ✅ Aprobado automáticamente

---

## 📊 Entender el Panel Lateral

### ⏳ Pendientes
Productos SIN imagen SKU_1.jpg (necesitan trabajo)

### ✅ Aprobados
Productos CON imagen SKU_1.jpg (completos)

Haz clic en cualquier producto para verlo en detalle.

---

## 🎨 4 Formas de Cargar Imágenes

### 1️⃣ Buscar Online (Recomendado)
- Gratis, sin límites
- Usa DuckDuckGo
- Rápido con caché

### 2️⃣ Subir desde PC
- Arrastra o carga archivo
- Soporta JPG, PNG, WebP
- Ideal para fotos profesionales

### 3️⃣ Pegar URL
- Copia URL de la web
- Descarga automáticamente
- Válida cualquier URL de imagen

### 4️⃣ Eliminar
- En pestaña "Previsualización"
- Botón 🗑️ al lado de cada imagen

---

## 💾 Datos y Archivos

### Datos se guardan en:
- `data/estado_imagenes.json` - Qué imágenes aprobaste
- `data/cache_busquedas.json` - Búsquedas previas (rápido)
- `output/imagenes_aprobadas/` - Imágenes finales procesadas

### NO se pierden si cierras la app ✅

---

## 📥 Exportar Resultados

**Generar reporte:**
1. Haz clic en "💾 Generar pendientes.csv"
2. Se crea: `output/pendientes.csv`
3. Contiene todos los productos sin imagen

---

## ❓ Preguntas Frecuentes

**¿Puedo editar productos después?**
- Sí, edita `productos.csv` y recarga la app

**¿Se guardan las búsquedas?**
- Sí, automáticamente en `cache_busquedas.json`
- Las búsquedas posteriores son más rápidas

**¿Puedo tener 3 variantes por producto?**
- Sí: SKU_1.jpg, SKU_2.jpg, SKU_3.jpg
- Todas se procesan igual

**¿Qué tamaño tienen las imágenes?**
- SKU_1/2/3: 1000x1000px
- SKU_mini: 300x300px (automática)

**¿Pierdo datos si desinstalo?**
- NO, si preservas las carpetas `data/` y `output/`

**¿Funciona sin internet?**
- Las búsquedas no, pero puedes subir archivos locales

---

## 🔧 Comandos Útiles

```bash
# Actualizar dependencias
pip install --upgrade -r requirements.txt

# Ver versión de Streamlit
streamlit --version

# Limpiar caché de Streamlit
streamlit cache clear

# Ver si todo está OK
streamlit run app.py --logger.level=debug
```

---

## 🚀 Próximas Mejoras (Fase 2)

- 📤 Exportar a Google Drive
- 📊 Integración Datamap1
- ☁️ Sincronización automática
- 🎯 Búsqueda avanzada

---

**¡Listo para usar! 🎉**

Si tienes problemas, consulta `TROUBLESHOOTING.md`
