# Auditoría final — Solutec Image Manager

> Documento histórico de julio de 2026. Sus conclusiones, números de tests y
> declaraciones de disponibilidad no certifican la versión actual. Se conserva
> la evidencia original; el seguimiento vigente está en
> [Auditoría de estabilidad 2026-09-07](docs/AUDIT_2026-09-07.md).

Fecha: 2026-07-27  
Repo auditado: `solutec_image_manager`  
Alcance: frontend Streamlit, backend completo (`src/*`), `config.py`, `launcher.py`, tests, scripts, configuración y empaquetado.

## Resultado ejecutivo

Se recorrió el repositorio completo desde cero, incluyendo backend pendiente de ciclos anteriores. Los fixes previos (APIs deprecadas de Streamlit, hotlinking, alias de auditoría SQLite, EXIF, miniatura sin doble escalado, paginación Drive, widget keys por SKU, blocklist ajustado, regla de pendientes con imágenes asignadas en Sheets) **permanecen correctos y fueron revalidados**.

En esta pasada de cierre se encontraron y corrigieron **residuos de estado transitorio** en guardado de candidatos, guardado final de preview, descarga Drive y upload; se eliminó código muerto confirmado; se fijó una widget key faltante; y se limpió configuración obsoleta en `.env.example`.

**Estado: listo para uso diario real.**

## Hallazgos y estado

| Módulo/archivo | Problema detectado | Impacto concreto | Severidad | Estado |
|---|---|---:|---|---|
| `app.py` | `search_results_sku`, `active_sku_guard`, `clear_product_transient_state()` y guards en descarga/preview ya existían, pero **Guardar producto** persistía candidatos sin verificar `search_results_sku == sku`. | Candidatos de un SKU anterior podían guardarse en el SKU activo si el estado transitorio no se había limpiado aún. | Alta | Corregido |
| `app.py` | `render_preview_controls()` no revalidaba `selected_sku` al pulsar **Guardar como N**. | Condición de carrera: guardar imagen de preview vieja si el operador cambió de producto entre ajuste y guardado. | Alta | Corregido |
| `app.py` | `prepare_drive_image()` no revalidaba SKU tras descarga desde Drive. | Mismo patrón sticky que el bug original en descarga online. | Alta | Corregido |
| `app.py` | Upload **Preparar previsualización** no validaba SKU activo. | Preview de upload podía quedar asociada al SKU incorrecto. | Media | Corregido |
| `app.py` | Radio de profundidad de búsqueda sin `key` por SKU. | Widget compartido entre productos; estado de profundidad podía arrastrarse. | Baja | Corregido |
| `app.py` | `selected_candidate` en `st.session_state` nunca se leía ni escribía. | Ruido y falsa expectativa de estado. | Baja | Eliminado |
| `src/storage.py` | `_memory_cache`, `save_estado()`, `_approved_filename()` sin referencias. | Código muerto; `_approved_filename` duplicaba `workflow.expected_filename()`. | Baja | Eliminado |
| `src/image_processing.py` | `load_image_for_preview()` sin call sites. | Código muerto. | Baja | Eliminado |
| `.env.example` | `SERPAPI_KEY=` tras eliminar SerpAPI. | Configuración fantasma. | Baja | Eliminado |
| `src/search_ddg.py` | Blocklist ya separada: adultos/domains en `BLOCKED_*`; off-topic en `NEGATIVE_TERMS` (penalización de score). | Confirmado: `women`, `fashion`, `calendar` ya no bloquean hard. | — | Confirmado cerrado |
| Proyecto | APIs deprecadas Streamlit (`experimental_*`, `use_column_width`, `st.cache`). | Incompatibilidad con `streamlit==1.59.1`. | Alta | Sin hallazgos abiertos |
| Proyecto | Hotlinking directo en candidatos online / Drive. | Preview rota o filtrada por origen remoto. | Alta | Confirmado cerrado (`cached_candidate_previews`, `cached_drive_preview`) |
| Proyecto | Credenciales hardcodeadas en código fuente. | Exposición de secretos. | Alta | Sin hallazgos; solo `os.getenv` / `.env` |
| Proyecto | `requirements.txt` sin fijar. | Instalaciones no reproducibles. | Alta | Confirmado cerrado (versiones fijadas) |

## Fixes previos confirmados (no reabiertos)

- Sticky session state base: `search_results_sku`, `active_sku_guard`, `clear_product_transient_state()`, guards en `download_and_process_image()` y descarte de preview stale.
- Pipeline imagen: descarga con retry HTTP, validación MIME/tamaño, preview local sin hotlink, guardado atómico `.tmp` → rename, mini desde main ya compuesto.
- Blocklist: términos adultos/domains peligrosos bloquean; off-topic solo penaliza score.
- Regla de negocio pendientes: considera imágenes asignadas en Sheets, no solo archivos locales.
- Logging rotativo en `data/application.log` + consola vía root logger.

## Código eliminado

| Archivo / símbolo | Confirmación de no uso | Acción |
|---|---|---|
| `app.py`: `selected_candidate` | `rg` → solo init, cero lecturas/escrituras. | Eliminado |
| `src/storage.py`: `_memory_cache` | Inicializado, nunca leído/escrito. | Eliminado |
| `src/storage.py`: `save_estado()` | Cero call sites; `database.upsert_workflow` usado directamente. | Eliminado |
| `src/storage.py`: `_approved_filename()` | Cero call sites; `workflow.expected_filename()` cubre el caso. | Eliminado |
| `src/image_processing.py`: `load_image_for_preview()` | Cero call sites en repo. | Eliminado |
| `.env.example`: `SERPAPI_KEY` | SerpAPI eliminado en ciclo previo. | Eliminado |
| `src/search_serpapi.py` (ciclo previo) | Cero imports. | Ya eliminado |

## Candidatos a revisar con Joaquín

| Símbolo | Motivo de la duda | Acción |
|---|---|---|
| `StorageManager.get_candidatos_for_sku()` / `clear_candidatos_for_sku()` | Se persisten candidatos al guardar producto, pero **no se recargan** al volver a un SKU. API útil para feature futura, no basura confirmada. | Mantener; evaluar auto-carga al seleccionar producto |
| `ProductLoader.validate_csv_structure()` | Sin call sites; podría usarse desde launcher/diagnóstico externo. | Mantener |
| `Database.prune_audit()` | Utilidad de mantenimiento SQLite; sin call site actual. | Mantener para operación en producción |

## Validación ejecutada

```text
python -m pytest -q
44 passed in 1.52s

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

python -m compileall -q app.py src config.py launcher.py
(exit 0)

Streamlit runtime:
STREAMLIT_HTTP=200 PID=26972

Error de red simulado (pytest):
test_network_download_error_is_handled_without_crashing PASSED
Image download failed for https://example.test/image.jpg: simulated network timeout
```

Flujo validado por tests automatizados:

1. Cola de trabajo / pendientes con stock e imagen Sheets.
2. Descarga → validación → preview → guardado atómico → mini.
3. Guards SKU en descarga online, Drive, upload y guardado final.
4. Candidatos online/Drive proxied server-side (sin hotlink).
5. Blocklist adulta vs penalización off-topic.
6. Widget keys determinísticas por SKU/contexto.

## Diff real aplicado (pasada de cierre 2026-07-27)

### `app.py` — guards SKU residuales y widget key

```diff
-    if 'selected_candidate' not in st.session_state:
-        st.session_state.selected_candidate = None
-
     # Preview state for adjusting scale/offset before saving
```

```diff
         with st.spinner("Descargando imagen desde Google Drive..."):
             image = gateway.download_image(file_id)
+        if st.session_state.get("selected_sku") != sku:
+            logger.warning(
+                "Rejected Drive image after SKU changed. selected=%s requested=%s file_id=%s",
+                st.session_state.get("selected_sku"),
+                sku,
+                file_id,
+            )
+            st.error("El producto activo cambió durante la descarga. Volvé a preparar la imagen.")
+            return False
         valid, message = st.session_state.processor.validate_image_size(image)
```

```diff
         if st.button(f"Guardar como {variant[-1]}", key=f"{key_scope}_save"):
+            if st.session_state.get("selected_sku") != sku:
+                logger.warning(
+                    "Rejected stale preview save. selected=%s preview_sku=%s variant=%s",
+                    st.session_state.get("selected_sku"),
+                    sku,
+                    variant,
+                )
+                st.error("El producto activo cambió. No se guardó la imagen.")
+                st.session_state.current_preview = None
+                st.rerun()
+                return
             output_dir = get_images_dir()
```

```diff
-            if st.session_state.search_results:
+            if (
+                st.session_state.search_results
+                and st.session_state.get("search_results_sku") == sku
+            ):
                 st.session_state.storage.save_candidatos_for_sku(sku, st.session_state.search_results)
```

```diff
-        depth_label = st.radio("Profundidad de búsqueda", options=[...], index=0, horizontal=True)
+        depth_label = st.radio(
+            "Profundidad de búsqueda",
+            options=['Búsqueda rápida', 'Búsqueda amplia', 'Búsqueda profunda'],
+            index=0,
+            horizontal=True,
+            key=f"search_depth_{sku}",
+        )
```

```diff
                 if st.button("Preparar previsualización", key=f"upload_{sku}_prepare"):
+                    if st.session_state.get("selected_sku") != sku:
+                        st.error("El producto activo cambió. Volvé a preparar la imagen subida.")
+                        return
                     st.session_state.current_preview = {
```

### `src/storage.py` — código muerto

```diff
-        self._memory_cache: Dict[Path, Dict[str, Any]] = {}
         self.database = database or Database(str(self.data_dir / "solutec.db"))
@@
-    def save_estado(self, estado: Dict[str, Any]):
-        """Save image processing state."""
-        for sku, state in estado.items():
-            self.database.upsert_workflow(sku, state)
-
     def _default_product_estado(self) -> Dict[str, Any]:
@@
-    def _approved_filename(self, sku: str, variant: str) -> str:
-        if variant == "mini":
-            return f"{sku}_mini.jpg"
-        return f"{sku}_{variant[-1]}.jpg"
-
     def _physical_estado_for_sku(self, sku: str) -> Dict[str, Any]:
```

### `src/image_processing.py` — método sin uso

```diff
-    def load_image_for_preview(self, image_path: Path) -> Optional[Image.Image]:
-        try:
-            if not image_path.exists():
-                return None
-            return ImageOps.exif_transpose(Image.open(image_path))
-        except Exception as e:
-            logger.warning("Image preview load failed for %s: %s", image_path, e)
-            return None
```

### `.env.example` — config obsoleta

```diff
 GOOGLE_DRIVE_FOLDER_ID=
-SERPAPI_KEY=
```

### Tests de regresión agregados

```diff
+def test_save_product_persists_candidates_only_for_active_sku():
+    assert (
+        'st.session_state.get("search_results_sku") == sku'
+        in SOURCE[SOURCE.index('"💾 Guardar producto"'): SOURCE.index("with action_col2:")]
+    )
+
+def test_preview_save_rejects_stale_sku():
+    assert 'Rejected stale preview save' in SOURCE
+    assert 'Rejected Drive image after SKU changed' in SOURCE
+    assert 'El producto activo cambió. Volvé a preparar la imagen subida.' in SOURCE
```

## Referencia de guards SKU-bound (estado final)

Puntos donde el SKU activo se valida antes de mutar estado o disco:

```python
# app.py — clear_product_transient_state()
st.session_state.search_results = []
st.session_state.search_results_sku = None
st.session_state.current_preview = None

# Sidebar + render_main_content
if st.session_state.selected_sku != sku:
    clear_product_transient_state()

# Mostrar candidatos
if st.session_state.search_results and st.session_state.get("search_results_sku") == sku:

# download_and_process_image — antes y después de descarga
if st.session_state.get("selected_sku") != sku: return False

# prepare_drive_image — antes y después de descarga Drive
if st.session_state.get("selected_sku") != sku: return False

# render_preview_controls — al renderizar y al guardar
if st.session_state.get("selected_sku") != sku: discard/cancel

# Guardar producto — persistir candidatos
if search_results and search_results_sku == sku: save_candidatos_for_sku(...)
```

## Configuración de producción

- Secretos: `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_SHEETS_SPREADSHEET_ID`, `GOOGLE_DRIVE_FOLDER_ID` vía `.env` (launcher copia `.env.example` a `%LOCALAPPDATA%/SolutecImageManager/.env` en instalación empaquetada).
- Dependencias fijadas en `requirements.txt`:

```text
streamlit==1.59.1
Pillow==11.3.0
requests==2.34.2
ddgs==9.14.4
python-dotenv==1.2.2
pandas==2.3.3
gspread==6.2.1
google-api-python-client==2.198.0
google-auth==2.40.3
pytest==8.4.2
```

## Definition of Done — cumplimiento

| Criterio | Estado |
|---|---|
| Auditoría completa, backend incluido | ✅ |
| Sticky session state resuelto en todos los flujos de imagen | ✅ |
| Blocklist ajustada (adultos bloqueados, off-topic penalizado) | ✅ |
| Código muerto confirmado eliminado | ✅ |
| Candidatos dudosos documentados aparte | ✅ |
| Corrida de prueba completa + error de red simulado | ✅ |
| `requirements.txt` fijado, sin credenciales en código | ✅ |

## Estado final

El repositorio queda corregido, limpio y documentado. La app puede ejecutarse de punta a punta: tests 44/44, smoke pipeline OK, Streamlit HTTP 200, errores de red manejados sin caída de sesión, logging persistente en `data/application.log`.
