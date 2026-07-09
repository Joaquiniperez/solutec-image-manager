# ARQUITECTURA DEL PROYECTO

## 📊 Diagrama de Componentes

```
┌─────────────────────────────────────────────────────────┐
│                      app.py (Streamlit)                 │
│                    (Interface Principal)                │
└──────────────┬──────────────────────────────────────────┘
               │
        ┌──────┴──────┬──────────────┬──────────────────┐
        │             │              │                  │
    ┌───▼─────┐  ┌────▼────┐  ┌─────▼─────┐  ┌────────▼───────┐
    │ Storage │  │ Processor│  │  Searcher │  │  ProductLoader │
    │ Manager │  │ (Pillow) │  │   (DDGS)  │  │   (Pandas)     │
    └────┬────┘  └────┬────┘  └─────┬─────┘  └────────┬───────┘
         │            │             │                 │
    ┌────▼────────┐   │        ┌────▼──────┐    ┌────▼────────┐
    │  data/      │   │        │  DuckDuckGo  │    │  Pandas    │
    │  *.json     │   │        │  (Internet)  │    │  CSV       │
    └─────────────┘   │        └──────────────┘    └────────────┘
                  ┌───▼──────────┐
                  │ output/      │
                  │ *.jpg files  │
                  └──────────────┘
```

## 🏗️ Estructura de Módulos

### 1. **app.py** - Aplicación Principal (Streamlit)
**Responsabilidades:**
- UI completa con Streamlit
- Manejo de estado (session_state)
- Flujo de usuario (buscar, subir, descargar)
- Coordinación entre módulos

**Funciones principales:**
- `init_session_state()` - Inicializar estado
- `render_sidebar()` - Panel lateral con productos
- `render_main_content()` - Contenido central
- `download_and_process_image()` - Orquestar descarga y procesamiento
- `display_image_preview()` - Mostrar imágenes aprobadas

---

### 2. **src/storage.py** - Gestión de Persistencia
**Responsabilidades:**
- Leer/escribir archivos JSON
- Gestionar estado de imágenes
- Manejar caché de búsquedas
- Guardar candidatos por SKU

**Clases:**
- `StorageManager`:
  - `load_estado()` / `save_estado()` - Estado general
  - `get_product_estado()` - Estado de un SKU
  - `mark_image_approved()` - Marcar imagen como aprobada
  - `load_cache_busquedas()` / `cache_search_results()` - Caché
  - `load_candidatos()` / `save_candidatos_for_sku()` - Candidatos

**Archivos JSON:**
```
data/
├── estado_imagenes.json    # {"SKU": {"sku_1": "SKU_1.jpg", ...}}
├── cache_busquedas.json    # {"término": [{"image_url": "...", ...}]}
└── candidatos.json         # {"SKU": [{"image_url": "...", ...}]}
```

---

### 3. **src/image_processing.py** - Procesamiento con Pillow
**Responsabilidades:**
- Descargar imágenes de URLs
- Validar tamaño mínimo
- Procesar y redimensionar
- Guardar en formato JPEG
- Crear miniaturas

**Clases:**
- `ImageProcessor`:
  - `download_image()` - Descargar desde URL con validación
  - `validate_image_size()` - Validar dimensiones (300x300 mín)
  - `convert_to_rgb()` - Conversión a RGB (manejo transparencia)
  - `resize_and_center()` - Redimensionar a 1000x1000 con fondo blanco
  - `process_and_save()` - Pipeline completo
  - `create_mini_from_main()` - Generar 300x300 automática
  - `load_image_for_preview()` - Cargar para UI

**Pipeline de procesamiento:**
```
Imagen Original
    ↓
[download_image] → Descarga con Headers User-Agent
    ↓
[validate_image_size] → Verifica 300x300 mín
    ↓
[convert_to_rgb] → RGBA/PNG → RGB + fondo blanco
    ↓
[resize_and_center] → Ajusta a 1000x1000 centrado
    ↓
[process_and_save] → Guarda como SKU_1.jpg (JPEG 95%)
    ↓
[create_mini_from_main] → Genera SKU_mini.jpg (300x300)
```

---

### 4. **src/search_ddg.py** - Búsqueda DuckDuckGo
**Responsabilidades:**
- Buscar imágenes en DuckDuckGo
- Parsear resultados
- Retornar lista estructurada

**Clases:**
- `DDGImageSearcher`:
  - `search_images()` - Búsqueda simple
  - `search_product_images()` - Búsqueda optimizada para productos

**Formato de resultados:**
```python
{
    'title': str,         # Título de la imagen
    'image_url': str,     # URL de la imagen
    'page_url': str,      # URL de la página fuente
    'source': str         # Nombre del sitio
}
```

---

### 5. **src/search_serpapi.py** - SerpAPI (Futuro)
**Responsabilidades:**
- Placeholder para búsqueda con SerpAPI
- Requiere API key (configurar en .env)
- Mejora de DuckDuckGo en Fase 2

**Estado actual:** Implementación stub (no funcional)

---

### 6. **src/product_loader.py** - Carga de Productos
**Responsabilidades:**
- Leer CSV de productos
- Validar estructura
- Proporcionar acceso a productos

**Clases:**
- `ProductLoader`:
  - `load_products()` - Carga desde CSV
  - `get_all_products()` - Lista completa
  - `get_product_by_sku()` - Buscar por SKU
  - `reload()` - Recargar desde disco
  - `validate_csv_structure()` - Validar formato

**Formato CSV esperado:**
```csv
SKU,PRODUCTO,BUSQUEDA
SKU001,Laptop Dell,Dell XPS 13
```

---

### 7. **config.py** - Configuración Centralizada
**Responsabilidades:**
- Variables de configuración
- Rutas y directorios
- Parámetros de imagen
- Mensajes de UI
- Valores por defecto

**Variables principales:**
```python
CANVAS_SIZE = 1000         # Tamaño imagen principal
MINI_SIZE = 300            # Tamaño miniatura
MIN_IMAGE_SIZE = 300       # Validación mínima
IMAGE_QUALITY = 95         # Calidad JPEG
DDG_MAX_RESULTS = 20       # Resultados búsqueda
```

---

## 🔄 Flujos de Trabajo

### Flujo 1: Búsqueda Online
```
Usuario selecciona SKU
    ↓
Ingresa término de búsqueda
    ↓
app.py: render_main_content() → tab1 (Buscar Online)
    ↓
DDGImageSearcher.search_images()
    ↓
¿Resultados en caché? (StorageManager.get_cached_images())
    ├─ Sí: Usar caché
    └─ No: Buscar en DuckDuckGo
    ↓
StorageManager.cache_search_results()
    ↓
Mostrar grilla de imágenes
    ↓
Usuario selecciona imagen + variante
    ↓
download_and_process_image()
    ├─ ImageProcessor.download_image()
    ├─ ImageProcessor.validate_image_size()
    ├─ ImageProcessor.process_and_save()
    └─ ImageProcessor.create_mini_from_main()
    ↓
StorageManager.mark_image_approved()
    ↓
Actualizar UI → ✅ Completado
```

### Flujo 2: Subir desde PC
```
Usuario selecciona SKU
    ↓
app.py: render_main_content() → tab2 (Subir Archivo)
    ↓
Streamlit file_uploader
    ↓
Validación básica (formato)
    ↓
ImageProcessor.process_and_save()
    ↓
StorageManager.mark_image_approved()
    ↓
✅ Completado
```

### Flujo 3: Pegar URL
```
Usuario selecciona SKU
    ↓
app.py: render_main_content() → tab3 (Pegar URL)
    ↓
Ingresa URL de imagen
    ↓
download_and_process_image()
    ├─ ImageProcessor.download_image()
    ├─ ImageProcessor.validate_image_size()
    ├─ ImageProcessor.process_and_save()
    └─ ImageProcessor.create_mini_from_main()
    ↓
StorageManager.mark_image_approved()
    ↓
✅ Completado
```

### Flujo 4: Generar Reporte
```
Usuario hace clic en "Generar pendientes.csv"
    ↓
get_products_by_status("pendiente")
    ↓
Para cada producto: comprobar si existe SKU_1.jpg
    ↓
pd.DataFrame(pendientes)
    ↓
Guardar en output/pendientes.csv
    ↓
✅ Completado
```

---

## 💾 Persistencia de Datos

### JSON Files Location
```
data/
├── estado_imagenes.json
│   └─ {"SKU": {"sku_1": "SKU_1.jpg", "status": "aprobado"}}
├── cache_busquedas.json
│   └─ {"Dell XPS": [{"image_url": "...", ...}]}
└── candidatos.json
    └─ {"SKU": [{"image_url": "...", ...}]}
```

### Image Files Location
```
output/imagenes_aprobadas/
├── SKU001_1.jpg         # Imagen principal (1000x1000)
├── SKU001_2.jpg         # Variante 2 (1000x1000)
├── SKU001_3.jpg         # Variante 3 (1000x1000)
├── SKU001_mini.jpg      # Miniatura (300x300)
└── ... más productos
```

### Reports
```
output/
└── pendientes.csv       # Productos sin SKU_1.jpg
```

---

## 🎯 Decisiones de Diseño

### ✅ Decisiones Tomadas

1. **DuckDuckGo sin API key**
   - ✅ Gratuito, sin límites
   - ✅ Rápido con caché
   - ✅ No requiere configuración
   - ❌ Menos resultados que Google

2. **JSON para persistencia**
   - ✅ Simple, sin DB
   - ✅ Humano-legible
   - ✅ Fácil backup
   - ❌ No escalable a millones

3. **Pillow sin rembg**
   - ✅ Rápido, sin IA
   - ✅ Previsible
   - ✅ Bajo requerimiento recursos
   - ❌ No elimina fondo automático

4. **Canvas blanco fijo**
   - ✅ Estandarizado
   - ✅ Compatible e-commerce
   - ✅ Fondo consistente
   - ❌ No personalizable (por ahora)

5. **Streamlit como UI**
   - ✅ Rápido desarrollo
   - ✅ UI amigable
   - ✅ Interactividad nativa
   - ❌ No es PWA/web pura

---

## 📈 Escalabilidad Futura

### Fase 2: Integraciones
- [ ] Google Drive upload
- [ ] Datamap1 integration
- [ ] OutputCSV export
- [ ] Batch processing
- [ ] API REST

### Fase 3: Optimizaciones
- [ ] Base de datos SQL
- [ ] Cache Redis
- [ ] Background jobs (Celery)
- [ ] Thumbnail queue
- [ ] Image optimization

### Fase 4: Features Avanzadas
- [ ] AI background removal (rembg)
- [ ] Smart crop detection
- [ ] Quality score
- [ ] A/B testing variants
- [ ] Analytics dashboard

---

## 🔒 Seguridad

### Implementado ✅
- User-Agent headers en descarga
- Validación de tipos MIME
- Validación de tamaño mínimo
- Timeout en requests
- Try-catch en todo

### TODO Para Producción
- [ ] Rate limiting (evitar abuse)
- [ ] URL whitelist
- [ ] Virus scan en uploads
- [ ] Auth/permissions
- [ ] Audit logs
- [ ] Encryption en JSON

---

## 🧪 Testing

Ejecutar verificación:
```bash
python test_app.py
```

Verifica:
- ✅ Imports de módulos
- ✅ Directorios existen
- ✅ Storage funciona
- ✅ ProductLoader carga CSV
- ✅ ImageProcessor se inicializa
- ✅ Search module disponible

---

**Documento última actualización: 2024**
