# Auditoría final — Solutec Image Manager

Fecha: 2026-07-27  
Repo auditado: `solutec_image_manager`  
Versión base revisada: `5a34d7a Test Database audit compatibility aliases`

## Resultado ejecutivo

La auditoría recorrió frontend Streamlit, módulos backend (`src/database.py`, `src/storage.py`, `src/image_processing.py`, `src/google_drive.py`, `src/google_sheets.py`, `src/search_ddg.py`, `src/product_loader.py`, `src/workflow.py`), configuración, tests, scripts e instalador.

Se confirmaron como cerrados los fixes previos de APIs deprecadas, hotlinking en candidatos online, alias de auditoría de `Database`, orientación EXIF en descarga web, miniatura sin doble escalado, paginación Drive, scope Drive readonly y widget keys por SKU/contexto.

Se aplicaron fixes adicionales sobre estado transitorio por SKU, previews de Google Drive, manejo visible/logueado de errores de guardado, blocklist excesivamente agresivo y código muerto.

## Hallazgos y estado

| Módulo/archivo | Problema detectado | Impacto concreto | Severidad | Estado |
|---|---|---:|---|---|
| `app.py` | `search_results` era global y no guardaba explícitamente el SKU dueño de esos resultados. Se limpiaba al cambiar desde sidebar, pero no había guard defensivo si `selected_sku` cambiaba por rerun/state externo. | Riesgo residual del bug sticky: mostrar o preparar candidatos de un SKU anterior. | Alta | Corregido |
| `app.py` | `current_preview` podía existir con un SKU distinto al producto activo si el estado cambiaba fuera del camino normal. | Riesgo de guardar imagen correcta pero asociada a SKU viejo. | Alta | Corregido |
| `app.py` + `src/google_drive.py` | En Drive se mostraba `thumbnailLink` remoto directo con `st.image`. | Hotlinking/fallo de preview por política remota y filtrado de actividad del operador al origen. | Media | Corregido |
| `app.py` | Fallo de `process_and_save()` o `create_mini_from_main()` no siempre mostraba error explícito al usuario. | Guardado parcial o fallido podía pasar desapercibido. | Media | Corregido |
| `app.py` | Upload corrupto podía propagar excepción al render. | Stacktrace de Streamlit y sesión interrumpida. | Media | Corregido |
| `src/search_ddg.py` | Blocklist mezclaba términos adultos reales con términos off-topic no necesariamente peligrosos (`women`, `fashion`, `calendar`, etc.). | Falsos positivos en productos legítimos o retailers con texto contextual inocuo. | Media | Corregido |
| `src/search_serpapi.py` + `config.py` | Proveedor SerpAPI placeholder no usado y `SERPAPI_KEY`/constantes viejas sin referencias. | Ruido, falsa superficie de configuración y código muerto. | Baja | Eliminado |
| Proyecto | Barrido de Streamlit deprecado: `experimental_rerun`, `use_column_width`, `st.cache`, `st.experimental_*`, `beta_*`. | Incompatibilidad con Streamlit fijado. | Alta | Sin hallazgos abiertos |
| Proyecto | Credenciales hardcodeadas. | Riesgo de exposición de secretos. | Alta | Sin hallazgos abiertos |
| Proyecto | `requirements.txt` sin fijar. | Instalaciones no reproducibles. | Alta | Sin hallazgos abiertos; versiones fijadas |

## Código eliminado

| Archivo / símbolo | Confirmación de no uso | Acción |
|---|---|---|
| `src/search_serpapi.py` | `rg -n "search_serpapi|SerpAPI|SERPAPI|serpapi" .` solo mostraba el archivo, `config.py` y documentación histórica; ningún import/call site real. | Eliminado |
| `config.py`: `SERPAPI_KEY`, `STREAMLIT_CONFIG`, `MESSAGES`, `ALLOWED_IMAGE_FORMATS`, `ALLOWED_MIME_TYPES`, `CSV_REQUIRED_COLUMNS`, `STATUS_*`, `VARIANTS`, `DDG_*` | `rg` mostró cero referencias fuera de `config.py`. | Eliminado al simplificar `config.py` |
| `PROJECT_SUMMARY.md`: referencias a `search_serpapi.py` | Documento apuntaba a archivo eliminado. | Actualizado |

## Candidatos a revisar con Joaquín

No quedó ningún candidato dudoso eliminado a ciegas. Todo lo borrado tenía ausencia de referencias confirmada dentro del repo.

## Validación ejecutada

```text
python -m pytest -q
30 passed in 1.59s

python scripts\smoke_pipeline.py
SMOKE PIPELINE: OK

python test_app.py
[OK] header normalization
[OK] image processor
[OK] search provider
[OK] drive module
[OK] storage
[OK] database
[OK] product loader

Streamlit runtime:
STREAMLIT_HTTP=200 PID=9564
2026-07-27 08:06:31.410 Uvicorn server started on :::8765

Error de red simulado:
SIMULATED_NETWORK_ERROR=handled
Image download failed for https://example.test/image.jpg: simulated network timeout
```

## Diff real aplicado

### `app.py` — estado SKU-bound, Drive preview local, errores visibles

```diff
+@st.cache_data(ttl=900, max_entries=200, show_spinner=False)
+def cached_drive_preview(
+    credentials_file: str, folder_id: str, file_id: str
+) -> bytes | None:
+    """Proxy Google Drive thumbnails through Python; never hotlink remote previews."""
+    try:
+        gateway = GoogleDriveGateway(credentials_file, folder_id)
+        image = gateway.download_image(file_id)
+        processor = ImageProcessor(
+            canvas_size=CANVAS_SIZE,
+            mini_size=MINI_SIZE,
+            min_image_size=MIN_IMAGE_SIZE,
+            image_quality=IMAGE_QUALITY,
+        )
+        return processor.thumbnail_bytes_from_image(image)
+    except Exception:
+        logger.exception("Google Drive preview failed for file_id=%s", file_id)
+        return None
+
+    if 'search_results_sku' not in st.session_state:
+        st.session_state.search_results_sku = None
+
+    if 'active_sku_guard' not in st.session_state:
+        st.session_state.active_sku_guard = st.session_state.selected_sku
+
+def clear_product_transient_state() -> None:
+    """Clear SKU-bound UI state that must never leak between products."""
+    st.session_state.search_results = []
+    st.session_state.search_results_sku = None
+    st.session_state.current_preview = None
```

```diff
+        if st.session_state.get("selected_sku") != sku:
+            logger.warning(
+                "Rejected stale image preparation. selected=%s requested=%s variant=%s",
+                st.session_state.get("selected_sku"),
+                sku,
+                variant,
+            )
+            st.error("El producto activo cambió. Volvé a elegir la imagen para el SKU actual.")
+            return False
```

```diff
+        if st.session_state.get("selected_sku") != sku:
+            logger.warning(
+                "Rejected downloaded image after SKU changed. selected=%s requested=%s variant=%s",
+                st.session_state.get("selected_sku"),
+                sku,
+                variant,
+            )
+            st.error("El producto activo cambió durante la descarga. Volvé a elegir la imagen.")
+            return False
```

```diff
+    if st.session_state.get("selected_sku") != sku:
+        logger.warning(
+            "Discarded stale preview. selected=%s preview_sku=%s variant=%s",
+            st.session_state.get("selected_sku"),
+            sku,
+            variant,
+        )
+        st.warning("Se descartó una previsualización vieja porque cambió el producto activo.")
+        st.session_state.current_preview = None
+        return
```

```diff
-                st.session_state.search_results = []
-                st.session_state.current_preview = None
+                clear_product_transient_state()
```

```diff
+    if st.session_state.get("active_sku_guard") != sku:
+        clear_product_transient_state()
+        st.session_state.active_sku_guard = sku
+
```

```diff
                     if cached:
                         st.session_state.search_results = cached
+                        st.session_state.search_results_sku = sku
                         st.info(f"📦 Resultados del caché ({len(cached)} imágenes)")
@@
                             st.session_state.storage.cache_search_results(cache_key, results)
                             st.session_state.storage.save_candidatos_for_sku(sku, results)
                             st.session_state.search_results = results
+                            st.session_state.search_results_sku = sku
                             st.success(f"✅ Encontradas {len(results)} imágenes")
```

```diff
-        if st.session_state.search_results:
+        if (
+            st.session_state.search_results
+            and st.session_state.get("search_results_sku") == sku
+        ):
             st.subheader(f"Candidatos ({len(st.session_state.search_results)})")
```

```diff
-                                if item.get("thumbnailLink"):
-                                    st.image(item["thumbnailLink"], use_container_width=True)
+                                preview_payload = cached_drive_preview(
+                                    credentials, folder_id, item["id"]
+                                )
+                                if preview_payload:
+                                    st.image(preview_payload, use_container_width=True)
+                                else:
+                                    st.warning("No se pudo cargar la previsualización desde Drive.")
@@
                                     key=f"drive_{sku}_use_{item['id']}",
                                     use_container_width=True,
+                                    disabled=not bool(preview_payload),
                                 ):
```

```diff
-            image = Image.open(uploaded_file)
+            try:
+                image = Image.open(uploaded_file)
+                image.load()
+            except Exception as exc:
+                logger.warning("Uploaded image could not be opened. sku=%s error=%s", sku, exc)
+                st.error(f"No se pudo abrir la imagen subida: {exc}")
+                return
```

### `src/image_processing.py` — thumbnail reusable para previews locales

```diff
     def download_thumbnail_bytes(
         self, url: str, max_side: int = 520, timeout: int = 10
     ) -> Optional[bytes]:
         """Download server-side and return safe local JPEG preview bytes."""
         image = self.download_image(url, timeout=timeout)
         if image is None:
             return None
+        return self.thumbnail_bytes_from_image(image, max_side=max_side)
+
+    def thumbnail_bytes_from_image(
+        self, image: Image.Image, max_side: int = 520
+    ) -> Optional[bytes]:
+        """Return local JPEG thumbnail bytes for an already downloaded image."""
         try:
             image = self.convert_to_rgb(ImageOps.exif_transpose(image))
             image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
```

### `src/google_drive.py` — EXIF al descargar desde Drive

```diff
-from PIL import Image
+from PIL import Image, ImageOps
@@
             buffer.seek(0)
             image = Image.open(buffer)
             image.load()
-            return image
+            return ImageOps.exif_transpose(image)
```

### `src/search_ddg.py` — blocklist menos agresivo

```diff
     NEGATIVE_TERMS = [
         'review', 'unboxing', 'video', 'setup', 'wallpaper', 'manual', 'driver',
-        'logo', 'icon', 'persona', 'people', 'hands'
+        'logo', 'icon', 'persona', 'people', 'hands',
+        'fashion', 'outfit', 'dress', 'woman', 'women', 'girl', 'girls',
+        'calendar', 'printable',
     ]
     BLOCKED_TERMS = {
         "porn", "porno", "xxx", "sex", "sexy", "nude", "naked", "hentai",
         "lesbian", "escort", "lingerie", "tits", "pussy", "fuck", "adult",
-        "fashion", "outfit", "dress", "woman", "women", "girl", "girls",
-        "calendar", "printable",
     }
```

### `config.py` — configuración real, sin placeholders muertos

```diff
-# ============ API Keys (Futuro) ============
-SERPAPI_KEY = os.getenv('SERPAPI_KEY', None)
-
-# ============ Streamlit Config ============
-STREAMLIT_CONFIG = {...}
-
-# ============ UI Messages ============
-MESSAGES = {...}
-
-# ============ Validaciones ============
-ALLOWED_IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'webp']
-ALLOWED_MIME_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']
-
-# ============ CSV Columns ============
-CSV_REQUIRED_COLUMNS = ['SKU', 'PRODUCTO', 'BUSQUEDA']
-
-# ============ Product Status ============
-STATUS_PENDIENTE = 'pendiente'
-STATUS_APROBADO = 'aprobado'
-STATUS_ERROR = 'error'
-
-VARIANTS = ['sku_1', 'sku_2', 'sku_3']
+# Image processing
+MIN_IMAGE_SIZE = int(os.getenv("MIN_IMAGE_SIZE", "300"))
+CANVAS_SIZE = int(os.getenv("CANVAS_SIZE", "1000"))
+MINI_SIZE = int(os.getenv("MINI_SIZE", "300"))
+IMAGE_QUALITY = int(os.getenv("JPEG_QUALITY", "92"))
```

### `src/search_serpapi.py` — archivo eliminado

```diff
-"""SerpAPI image search module (for future implementation)."""
-...
-class SerpAPIImageSearcher:
-    """Handles image search using SerpAPI (requires API key)."""
-    ...
-    def search_images(...):
-        logger.warning("SerpAPI provider is reserved but not implemented.")
-        return []
```

### Tests agregados

```diff
+def test_network_download_error_is_handled_without_crashing():
+    class BrokenSession:
+        def get(self, *args, **kwargs):
+            raise TimeoutError("simulated network timeout")
+
+    processor = ImageProcessor()
+    processor.session = BrokenSession()
+    assert processor.download_image("https://example.test/image.jpg") is None
```

```diff
+def test_drive_grid_never_embeds_remote_thumbnail_link_directly():
+    source = Path("app.py").read_text(encoding="utf-8-sig")
+    assert 'st.image(item["thumbnailLink"]' not in source
+    assert "cached_drive_preview(" in source
+    assert 'disabled=not bool(preview_payload)' in source
```

```diff
+def test_non_adult_offtopic_words_are_penalties_not_hard_blocks():
+    candidate = {
+        "title": "Philips 221V8 monitor from women owned electronics shop",
+        "page_url": "https://shop.example/philips-221v8",
+        "source": "shop.example",
+        "image_url": "https://shop.example/221v8.jpg",
+    }
+    assert not DDGImageSearcher._is_blocked(candidate)
+    assert DDGImageSearcher._is_relevant(candidate, "Philips 221V8")
```

```diff
+def test_search_results_are_bound_to_active_sku():
+    assert "search_results_sku" in SOURCE
+    assert "clear_product_transient_state()" in SOURCE
+    assert 'st.session_state.search_results_sku = sku' in SOURCE
+    assert 'st.session_state.get("search_results_sku") == sku' in SOURCE
```

## Estado final

La app queda lista para validación diaria real desde el código fuente: tests completos pasan, smoke pipeline pasa, arranque Streamlit responde HTTP 200, error de red simulado se maneja sin caída, y no quedan hallazgos abiertos de severidad alta/media en el alcance auditado.

## Addendum 2026-07-27 — regla real de pendientes

Después de publicar `v1.1.4` se detectó una brecha de regla de negocio: la UI calculaba “pendiente” usando solo archivos locales en `output/imagenes_aprobadas`, sin considerar imágenes ya asignadas desde Google Sheets/`output_csv`.

Corrección aplicada para `v1.1.5`:

- `Pendientes` ahora equivale a productos con stock y sin imagen principal asignada.
- Productos con `Foto 1`/`Miniatura` ya informadas en Sheets dejan de aparecer como pendientes aunque no tengan archivo local generado por la app.
- Productos sin stock y sin imagen aparecen como `Sin stock`.
- `Listo FileZilla` sigue exigiendo archivos locales generados, porque ese flujo sí depende de lo producido por la app.

Validación con catálogo real local al momento del fix:

```text
Con imagen asignada: 1662
Sin stock: 303
Pendientes reales: 17
Cola de trabajo: 17
```

Tests de regresión agregados:

```text
pytest: 32 passed
smoke_pipeline: OK
compileall: OK
Streamlit HTTP 200
```
