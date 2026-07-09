# GUÍA DE SOLUCIÓN DE PROBLEMAS

## ❌ Errores Comunes y Soluciones

### 1. "Module not found: streamlit"

**Problema:** Python no encuentra Streamlit

**Solución:**
```bash
# Asegúrate de estar en el entorno virtual
venv\Scripts\activate  # Windows
source venv/bin/activate  # macOS/Linux

# Reinstala las dependencias
pip install -r requirements.txt
```

---

### 2. "CSV file not found: productos.csv"

**Problema:** La app no encuentra el archivo CSV

**Solución:**
- Verifica que `productos.csv` esté en la raíz del proyecto
- Comprueba el nombre exacto (sin espacios, puntuación correcta)
- Abre la terminal en la carpeta correcta:
  ```bash
  cd path/to/solutec_image_manager
  streamlit run app.py
  ```

---

### 3. "Imagen muy pequeña: XXxYYpx (mínimo: 300x300px)"

**Problema:** La imagen descargada es muy pequeña

**Solución:**
- Busca imágenes de mayor resolución
- En DuckDuckGo filtra por tamaño (Settings → Size → Large)
- Intenta con otro término de búsqueda
- Sube manualmente una imagen más grande

---

### 4. "No se pudo descargar la imagen"

**Problema:** El descarga falla

**Causas posibles:**
- URL inválida o expirada
- El sitio web bloquea descargas automáticas
- Sin conexión a internet
- El archivo no es una imagen válida

**Solución:**
- Verifica que la URL sea correcta (empieza con http/https)
- Intenta descargar la imagen en tu navegador primero
- Usa otra imagen de otro sitio
- Comprueba tu conexión de internet

---

### 5. "Error: Permission denied" o "Access denied"

**Problema:** No hay permisos para crear/escribir archivos

**Solución:**
- En Windows: Ejecuta como Administrador
  ```bash
  # Click derecho en install.bat → "Run as administrator"
  ```
- En macOS/Linux: Verifica permisos
  ```bash
  chmod +x install.sh run.sh
  bash install.sh
  ```

---

### 6. La aplicación está lenta o se congela

**Problema:** Streamlit no responde

**Solución:**
- Primera búsqueda en DDG puede tardar 10-30 segundos
- Las búsquedas posteriores son más rápidas (caché)
- Cierra otras pestañas del navegador
- Reinicia Streamlit (Ctrl+C y vuelve a ejecutar)
- Aumenta RAM disponible (cierra otras aplicaciones)

---

### 7. "Error processing image" o "Error saving image"

**Problema:** Error al procesar/guardar la imagen

**Solución:**
```bash
# Verifica que exista la carpeta output
# Crea manualmente si es necesario:
mkdir output
mkdir output/imagenes_aprobadas

# Luego reinicia la aplicación
streamlit run app.py
```

---

### 8. Las imágenes guardadas están de mala calidad

**Problema:** Las imágenes procesadas se ven pixeladas

**Solución:**
- Asegúrate de descargar imágenes de ALTA RESOLUCIÓN
- El canvas es 1000x1000px - imágenes pequeñas se agrandan
- Si la fuente es 300x300px, la salida será borrosa
- Busca imágenes de al menos 800x800px

---

### 9. "JSON decode error" en data/

**Problema:** Los archivos JSON están dañados

**Solución:**
```bash
# Elimina los archivos JSON corruptos
# Serán recreados automáticamente:
rm data/estado_imagenes.json
rm data/cache_busquedas.json
rm data/candidatos.json

# Reinicia la aplicación
streamlit run app.py
```

---

### 10. Los cambios no se guardan

**Problema:** Las imágenes aprobadas desaparecen al recargar

**Solución:**
- Verifica que `estado_imagenes.json` existe y tiene contenido
- Revisa que `output/imagenes_aprobadas/` tiene los .jpg guardados
- Si está vacío, las imágenes se perdieron
- Copia de respaldo: `data/backup/` (si existe)

---

## 🔍 Debugging Avanzado

### Ver logs detallados

**En Windows:**
```bash
streamlit run app.py --logger.level=debug
```

**En Terminal:**
- Abre Herramientas de Desarrollador (F12 en Streamlit)
- Console muestra errores JavaScript
- Terminal muestra errores Python

### Limpiar caché de Streamlit

```bash
streamlit cache clear
```

### Verificar que Python está correctamente instalado

```bash
python --version  # Debe ser 3.11 o superior
pip --version
```

### Ver dependencias instaladas

```bash
pip list
```

---

## 📞 Información para Soporte

Si necesitas reportar un error, incluye:

1. **Versión de Python:**
   ```bash
   python --version
   ```

2. **Sistema Operativo:** (Windows 10/11, macOS, Linux)

3. **Mensaje de error exacto** (copia de la terminal)

4. **Pasos para reproducir** (qué hacías cuando ocurrió)

5. **Contenido de `productos.csv`** (primeras 2-3 líneas)

---

## ✅ Verificación de Salud

Para verificar que todo está bien:

```bash
# 1. Activa venv
venv\Scripts\activate  # Windows

# 2. Verifica dependencias
pip list | grep -E "streamlit|Pillow|requests|ddgs|pandas"

# 3. Verifica estructura
ls -la data/
ls -la output/
cat productos.csv | head -3

# 4. Prueba import de módulos
python -c "from src.storage import StorageManager; print('✅ storage OK')"
python -c "from src.image_processing import ImageProcessor; print('✅ image_processing OK')"
python -c "from src.search_ddg import DDGImageSearcher; print('✅ search_ddg OK')"
python -c "from src.product_loader import ProductLoader; print('✅ product_loader OK')"

# 5. Inicia la app
streamlit run app.py
```

Si ves "✅ OK" en todos, ¡está listo para usar!

---

## 📝 Checklist de Verificación

Antes de reportar un problema, verifica:

- [ ] Estoy en la carpeta correcta: `cd solutec_image_manager`
- [ ] Entorno virtual activado: `source venv/bin/activate` o `venv\Scripts\activate`
- [ ] Dependencias instaladas: `pip install -r requirements.txt`
- [ ] `productos.csv` existe y tiene formato correcto
- [ ] `data/` y `output/` existen
- [ ] Sin caracteres especiales en rutas
- [ ] Python 3.11+ instalado
- [ ] Conexión a internet activa (para DuckDuckGo)

---

**¡Listo! Si sigues teniendo problemas, contacta al equipo de soporte.**
