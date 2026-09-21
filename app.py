"""Solutec Image Manager - Streamlit Application"""

import streamlit as st
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
import html
import json
import hashlib
import logging
from logging.handlers import RotatingFileHandler
import platform
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

# Agregar src al path para importar mÃ³dulos
sys.path.insert(0, str(Path(__file__).parent))

from src.storage import StorageManager
from src.image_processing import ImageProcessor
from src.search_ddg import DDGImageSearcher, SEARCH_CACHE_VERSION
from src.product_loader import ProductLoader
from src.database import Database
from src.google_sheets import (
    GoogleSheetsGateway,
    SheetsConflictError,
    download_public_worksheet,
)
from src.google_drive import (
    DriveAccessError,
    DriveConfigurationError,
    GoogleDriveGateway,
)
from config import (
    CONFIG_ERRORS,
    CANVAS_SIZE,
    MINI_SIZE,
    MIN_IMAGE_SIZE,
    IMAGE_QUALITY,
    get_data_dir,
    get_images_dir,
    get_output_dir,
    get_productos_path,
)
from src.workflow import (
    assigned_inventory,
    combined_image_status,
    effective_status,
    export_data_map_1,
    export_output_csv_updates,
    file_inventory,
    image_status,
)

# Cargar variables de entorno
load_dotenv()

# ============ ConfiguraciÃ³n de Streamlit ============
st.set_page_config(
    page_title="Solutec Image Manager",
    page_icon="🖼️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============ InicializaciÃ³n de Estado ============
DEFAULT_PRODUCT_SCALE = 0.82
logger = logging.getLogger("solutec")


@st.cache_data(ttl=90, show_spinner=False)
def cached_drive_files(credentials_file: str, folder_id: str):
    return GoogleDriveGateway(credentials_file, folder_id).list_images()


@st.cache_data(ttl=900, max_entries=100, show_spinner=False)
def cached_candidate_previews(urls: tuple[str, ...]) -> dict[str, bytes | None]:
    """Proxy remote thumbnails through Python to avoid browser hotlink blocks."""
    def fetch(url: str):
        processor = ImageProcessor(
            canvas_size=CANVAS_SIZE,
            mini_size=MINI_SIZE,
            min_image_size=MIN_IMAGE_SIZE,
            image_quality=IMAGE_QUALITY,
        )
        return url, processor.download_thumbnail_bytes(url)

    previews: dict[str, bytes | None] = {}
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(urls)))) as executor:
        futures = [executor.submit(fetch, url) for url in urls]
        for future in as_completed(futures):
            try:
                url, payload = future.result()
                previews[url] = payload
            except Exception:
                logger.exception("Candidate preview worker failed")
    return previews


@st.cache_data(ttl=900, max_entries=200, show_spinner=False)
def cached_drive_preview(
    credentials_file: str, folder_id: str, file_id: str
) -> bytes | None:
    """Proxy Google Drive thumbnails through Python; never hotlink remote previews."""
    try:
        gateway = GoogleDriveGateway(credentials_file, folder_id)
        image = gateway.download_image(file_id)
        processor = ImageProcessor(
            canvas_size=CANVAS_SIZE,
            mini_size=MINI_SIZE,
            min_image_size=MIN_IMAGE_SIZE,
            image_quality=IMAGE_QUALITY,
        )
        return processor.thumbnail_bytes_from_image(image)
    except Exception:
        logger.exception("Google Drive preview failed for file_id=%s", file_id)
        return None


def init_session_state():
    """Initialize Streamlit session state variables."""
    data_dir = get_data_dir()
    output_dir = get_output_dir()
    products_file = get_productos_path()
    approved_images_dir = get_images_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    if not logger.handlers:
        handler = RotatingFileHandler(
            data_dir / "application.log",
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

    # A fresh desktop installation starts ready to use: obtain the public
    # output_csv snapshot before creating the product loader.
    if (
        not Path(products_file).exists()
        and os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")
        and os.getenv("OUTPUT_WORKSHEET_GID")
    ):
        try:
            download_public_worksheet(
                os.environ["GOOGLE_SHEETS_SPREADSHEET_ID"],
                os.environ["OUTPUT_WORKSHEET_GID"],
                str(products_file),
            )
        except Exception as exc:
            logger.exception("Initial Google Sheets synchronization failed")
            st.session_state["startup_sync_error"] = str(exc)

    if 'storage' not in st.session_state:
        st.session_state.storage = StorageManager(
            data_dir=str(data_dir),
            approved_images_dir=str(approved_images_dir)
        )
        st.session_state.storage.ensure_search_cache_version(SEARCH_CACHE_VERSION)

    if 'database' not in st.session_state:
        st.session_state.database = st.session_state.storage.database
    
    if 'audit' not in st.session_state:
        st.session_state.audit = st.session_state.database
    
    if 'processor' not in st.session_state:
        st.session_state.processor = ImageProcessor(
            canvas_size=CANVAS_SIZE,
            mini_size=MINI_SIZE,
            min_image_size=MIN_IMAGE_SIZE,
            image_quality=IMAGE_QUALITY,
        )
    
    if 'searcher' not in st.session_state:
        st.session_state.searcher = DDGImageSearcher(max_results=20)
    
    if 'loader' not in st.session_state:
        st.session_state.loader = ProductLoader(csv_path=str(products_file))
        st.session_state.database.sync_products(st.session_state.loader.get_all_products())
    
    if 'selected_sku' not in st.session_state:
        st.session_state.selected_sku = None
    
    if 'search_results' not in st.session_state:
        st.session_state.search_results = []

    if 'search_results_sku' not in st.session_state:
        st.session_state.search_results_sku = None
    
    # Preview state for adjusting scale/offset before saving
    if 'current_preview' not in st.session_state:
        st.session_state.current_preview = None

    if 'active_sku_guard' not in st.session_state:
        st.session_state.active_sku_guard = st.session_state.selected_sku


def clear_product_transient_state() -> None:
    """Clear SKU-bound UI state that must never leak between products."""
    st.session_state.search_results = []
    st.session_state.search_results_sku = None
    st.session_state.current_preview = None


def sync_search_input(sku: str) -> None:
    """Keep the search box aligned with the product's editable search."""
    st.session_state[f"search_input_{sku}"] = st.session_state[f"busqueda_edit_{sku}"]


def refresh_status_index() -> dict:
    """Compute each SKU inventory once per Streamlit rerun."""
    states = st.session_state.storage.load_estado()
    products = st.session_state.loader.get_all_products()
    by_sku = {product["SKU"]: product for product in products}
    index = {}
    images_dir = get_images_dir()
    for sku, product in by_sku.items():
        state = {
            **st.session_state.storage._default_product_estado(),
            **states.get(sku, {}),
        }
        inventory = file_inventory(sku, images_dir)
        physical = image_status(inventory)
        assigned = assigned_inventory(product)
        catalog_or_local = combined_image_status(inventory, product)
        visible_image_status = (
            "sin_stock"
            if catalog_or_local == "pendiente" and product.get("HAS_STOCK") != "1"
            else catalog_or_local
        )
        index[sku] = {
            "estado": state,
            "product": product,
            "sku_1_exists": bool(inventory.get("sku_1")),
            "mini_exists": bool(inventory.get("mini")),
            "has_any_image": any(inventory.values()),
            "inventory": inventory,
            "assigned_inventory": assigned,
            "local_image_status": physical,
            "image_status": visible_image_status,
            "status": effective_status(
                visible_image_status, state.get("workflow_status", "")
            ),
        }
    st.session_state.status_index = index
    return index


def get_product_status(sku: str) -> dict:
    """Get status information for a product."""
    return st.session_state.get("status_index", {}).get(
        sku,
        {
            "estado": {},
            "product": st.session_state.loader.get_product_by_sku(sku),
            "inventory": {},
            "assigned_inventory": {},
            "local_image_status": "pendiente",
            "image_status": "pendiente",
            "status": "pendiente",
        },
    )


def get_products_by_status(status: str) -> list:
    """Get products filtered by status."""
    return [
        item["product"]
        for item in st.session_state.status_index.values()
        if item["status"] == status
    ]


# ============ Funciones Auxiliares ============
def download_and_process_image(
    url: str, sku: str, variant: str, origin: str = "online"
) -> bool:
    """
    Download image from URL, process it, and save.
    
    Args:
        url: Image URL
        sku: Product SKU
        variant: Image variant (sku_1, sku_2, sku_3)
        
    Returns:
        True if successful
    """
    try:
        if st.session_state.get("selected_sku") != sku:
            logger.warning(
                "Rejected stale image preparation. selected=%s requested=%s variant=%s",
                st.session_state.get("selected_sku"),
                sku,
                variant,
            )
            st.error("El producto activo cambió. Volvé a elegir la imagen para el SKU actual.")
            return False

        # Descargar imagen
        with st.spinner(f"Descargando imagen..."):
            image = st.session_state.processor.download_image(url)

            if image is None:
                logger.warning(
                    "Image download returned no image. sku=%s variant=%s origin=%s url=%s",
                    sku,
                    variant,
                    origin,
                    url,
                )
                st.error("❌ No se pudo descargar la imagen. Verificá la URL.")
                return False

        # Validar tamaÃ±o
        is_valid, message = st.session_state.processor.validate_image_size(image)
        if not is_valid:
            logger.warning(
                "Image rejected by validation. sku=%s variant=%s origin=%s message=%s",
                sku,
                variant,
                origin,
                message,
            )
            st.error(f"❌ {message}")
            return False

        if st.session_state.get("selected_sku") != sku:
            logger.warning(
                "Rejected downloaded image after SKU changed. selected=%s requested=%s variant=%s",
                st.session_state.get("selected_sku"),
                sku,
                variant,
            )
            st.error("El producto activo cambió durante la descarga. Volvé a elegir la imagen.")
            return False

        # Prepare preview state instead of immediate save
        st.session_state.current_preview = {
            'pil': image,
            'sku': sku,
            'variant': variant,
            'source_url': url,
            'scale': DEFAULT_PRODUCT_SCALE,
            'offset_x': 0,
            'offset_y': 0,
            'origin': origin,
        }
        return True

    except Exception as e:
        logger.exception(
            "Image preparation crashed. sku=%s variant=%s origin=%s url=%s",
            sku,
            variant,
            origin,
            url,
        )
        st.error(f"❌ Error: {str(e)}")
        return False


def prepare_drive_image(file_id: str, sku: str, variant: str) -> bool:
    try:
        if st.session_state.get("selected_sku") != sku:
            st.error("El producto activo cambió. Volvé a preparar la imagen desde Drive.")
            return False
        gateway = GoogleDriveGateway(
            os.getenv("GOOGLE_APPLICATION_CREDENTIALS", ""),
            os.getenv("GOOGLE_DRIVE_FOLDER_ID", ""),
        )
        with st.spinner("Descargando imagen desde Google Drive..."):
            image = gateway.download_image(file_id)
        if st.session_state.get("selected_sku") != sku:
            logger.warning(
                "Rejected Drive image after SKU changed. selected=%s requested=%s file_id=%s",
                st.session_state.get("selected_sku"),
                sku,
                file_id,
            )
            st.error("El producto activo cambió durante la descarga. Volvé a preparar la imagen.")
            return False
        valid, message = st.session_state.processor.validate_image_size(image)
        if not valid:
            logger.warning(
                "Drive image rejected by validation. sku=%s variant=%s file_id=%s message=%s",
                sku,
                variant,
                file_id,
                message,
            )
            st.error(message)
            return False
        st.session_state.current_preview = {
            "pil": image,
            "sku": sku,
            "variant": variant,
            "source_url": f"google-drive:{file_id}",
            "scale": DEFAULT_PRODUCT_SCALE,
            "offset_x": 0,
            "offset_y": 0,
            "origin": "drive",
        }
        return True
    except (DriveConfigurationError, DriveAccessError) as exc:
        logger.warning("Google Drive image preparation failed: %s", exc)
        st.error(str(exc))
        return False
    except Exception as exc:
        logger.exception(
            "Unexpected Google Drive image preparation failure. sku=%s variant=%s file_id=%s",
            sku,
            variant,
            file_id,
        )
        st.error(f"No se pudo preparar la imagen desde Drive: {exc}")
        return False


def display_image_preview(sku: str, context: str):
    """Display preview of already approved images."""
    output_dir = get_images_dir()
    
    cols = st.columns(5)

    # SKU_1, SKU_2, SKU_3, SKU_4, SKU_mini
    variants = ["sku_1", "sku_2", "sku_3", "sku_4", "mini"]
    for idx, variant in enumerate(variants):
        with cols[idx]:
            if variant == 'mini':
                image_path = output_dir / f"{sku}_mini.jpg"
                label = 'mini'
            else:
                image_path = output_dir / f"{sku}_{variant[-1]}.jpg"
                label = variant[-1]

            if image_path.exists():
                st.image(str(image_path), width="stretch", caption=f"Imagen: {label}")
                if st.button(
                    f"🗑️ Eliminar {label}",
                    key=f"{context}_{sku}_delete_{variant}",
                ):
                    image_path.unlink()
                    st.session_state.storage.sync_estado_with_files([sku])
                    st.session_state.audit.record("delete_image", sku, {"variant": variant, "file": image_path.name})
                    st.rerun()
            else:
                st.info(f"No hay imagen {label}")


def render_preview_controls(context: str):
    """Render preview controls when `st.session_state.current_preview` is set."""
    preview = st.session_state.current_preview
    if not preview:
        return

    st.subheader("🔧 Ajustes de previsualización antes de guardar")
    pil = preview['pil']
    sku = preview['sku']
    variant = preview['variant']
    if st.session_state.get("selected_sku") != sku:
        logger.warning(
            "Discarded stale preview. selected=%s preview_sku=%s variant=%s",
            st.session_state.get("selected_sku"),
            sku,
            variant,
        )
        st.warning("Se descartó una previsualización vieja porque cambió el producto activo.")
        st.session_state.current_preview = None
        return
    if preview.get("origin") and preview["origin"] != context:
        return
    key_scope = f"{context}_{sku}_{variant}"

    col1, col2 = st.columns([3, 1])
    with col1:
        scale = st.slider("Escala del producto", 0.35, 0.95, float(preview.get('scale', DEFAULT_PRODUCT_SCALE)), step=0.01, key=f"{key_scope}_scale")
        offset_x = st.number_input("Offset X (px)", min_value=-500, max_value=500, value=int(preview.get('offset_x', 0)), step=1, key=f"{key_scope}_offset_x")
        offset_y = st.number_input("Offset Y (px)", min_value=-500, max_value=500, value=int(preview.get('offset_y', 0)), step=1, key=f"{key_scope}_offset_y")

    # Update session state
    st.session_state.current_preview['scale'] = scale
    st.session_state.current_preview['offset_x'] = offset_x
    st.session_state.current_preview['offset_y'] = offset_y

    # Render preview image bytes
    preview_bytes = st.session_state.processor.render_preview_bytes(pil, CANVAS_SIZE, scale=scale, offset_x=offset_x, offset_y=offset_y)
    if preview_bytes:
        st.image(preview_bytes, width="stretch")

    # Confirmation must survive the rerun triggered by its own button.
    output_dir = get_images_dir()
    output_path = output_dir / f"{sku}_{variant[-1]}.jpg"
    col_a, col_b = st.columns(2)
    with col_a:
        save_requested = st.button(f"Guardar como {variant[-1]}", key=f"{key_scope}_save")
        if save_requested and output_path.exists():
            preview["overwrite_requested"] = True
        overwriting = bool(preview.get("overwrite_requested"))
        if overwriting:
            st.warning(f"El archivo {output_path.name} ya existe.")
            c_yes, c_no = st.columns(2)
            save_requested = c_yes.button("Sobrescribir", key=f"{key_scope}_overwrite")
            if c_no.button("Cancelar", key=f"{key_scope}_cancel_overwrite"):
                preview.pop("overwrite_requested", None)
                st.rerun()

        if save_requested:
            if st.session_state.get("selected_sku") != sku:
                logger.warning(
                    "Rejected stale preview save. selected=%s preview_sku=%s variant=%s",
                    st.session_state.get("selected_sku"), sku, variant,
                )
                st.error("El producto activo cambió. No se guardó la imagen.")
                st.session_state.current_preview = None
                st.rerun()
                return
            success = st.session_state.processor.process_and_save(
                pil, output_path, CANVAS_SIZE, scale=scale, offset_x=offset_x, offset_y=offset_y
            )
            if not success:
                logger.error("Image save failed. sku=%s variant=%s file=%s", sku, variant, output_path.name)
                st.error("No se pudo procesar o guardar la imagen.")
                return
            mini_ok = True
            if variant == "sku_1":
                mini_path = output_dir / f"{sku}_mini.jpg"
                mini_ok = st.session_state.processor.create_mini_from_main(output_path, mini_path)
            st.session_state.storage.mark_image_approved(sku, variant, output_path.name)
            st.session_state.audit.record(
                "save_image", sku,
                {"variant": variant, "file": output_path.name, "overwrite": overwriting},
            )
            if not mini_ok:
                logger.error("Mini thumbnail creation failed. sku=%s", sku)
                st.error("La imagen principal se guardó, pero no se pudo crear la miniatura.")
                return
            st.success(f"✅ Imagen guardada: {output_path.name}")
            st.session_state.current_preview = None
            st.rerun()
    with col_b:
        if st.button("Cancelar", key=f"{key_scope}_cancel"):
            st.session_state.current_preview = None
            st.rerun()


# ============ SIDEBAR ============
def render_sidebar():
    """Render sidebar with product list."""
    st.sidebar.title("Productos")
    startup_error = st.session_state.get("startup_sync_error")
    if startup_error:
        st.sidebar.error(f"No se pudo sincronizar al iniciar: {startup_error}")
    if st.session_state.loader.last_error:
        st.sidebar.warning(st.session_state.loader.last_error)

    with st.sidebar.expander("Google Sheets"):
        credentials_file = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        write_configured = bool(
            os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")
            and credentials_file
            and Path(credentials_file).is_file()
        )
        public_configured = bool(
            os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")
            and os.getenv("OUTPUT_WORKSHEET_GID")
        )
        st.caption(
            "Lectura y escritura configuradas"
            if write_configured
            else "Lectura pública configurada; escritura deshabilitada"
            if public_configured
            else "Modo CSV local"
        )
        if st.button("Sincronizar output_csv", disabled=not (write_configured or public_configured)):
            try:
                if write_configured:
                    gateway = GoogleSheetsGateway(
                        os.environ["GOOGLE_SHEETS_SPREADSHEET_ID"],
                        os.environ["GOOGLE_APPLICATION_CREDENTIALS"],
                    )
                    rows = gateway.replace_local_catalog(
                        os.getenv("OUTPUT_WORKSHEET", "output_csv"),
                        os.getenv("PRODUCTOS_FILE", "productos.csv"),
                    )
                else:
                    rows = download_public_worksheet(
                        os.environ["GOOGLE_SHEETS_SPREADSHEET_ID"],
                        os.environ["OUTPUT_WORKSHEET_GID"],
                        os.getenv("PRODUCTOS_FILE", "productos.csv"),
                    )
                st.session_state.loader.reload()
                st.session_state.database.sync_products(
                    st.session_state.loader.get_all_products()
                )
                st.session_state.database.audit("sheets_sync", details={"rows": rows})
                st.success(f"{rows} productos sincronizados")
                st.rerun()
            except Exception as exc:
                logger.exception("Manual Google Sheets synchronization failed")
                st.error(f"No se pudo sincronizar: {exc}")

    with st.sidebar.expander("Google Drive"):
        credentials = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")
        drive_ready = bool(credentials and Path(credentials).is_file() and folder_id)
        st.caption(
            "Configurado para lectura"
            if drive_ready
            else "Configurá credenciales y GOOGLE_DRIVE_FOLDER_ID"
        )
        if st.button("Ver todo lo pendiente en Drive", disabled=not drive_ready):
            try:
                files = cached_drive_files(credentials, folder_id)
                rows = []
                for pending in st.session_state.loader.get_work_queue():
                    if get_product_status(pending["SKU"])["status"] != "pendiente":
                        continue
                    matches = GoogleDriveGateway.match_files(
                        files, pending["SKU"], pending.get("BUSQUEDA", "")
                    )
                    rows.append(
                        {
                            "SKU": pending["SKU"],
                            "Producto": pending["PRODUCTO"],
                            "Archivos": len(matches),
                            "Coincidencias": ", ".join(
                                item["name"] for item in matches[:3]
                            )
                            or "Sin archivos",
                        }
                    )
                st.session_state.drive_pending_report = rows
            except (DriveConfigurationError, DriveAccessError) as exc:
                logger.warning("Drive aggregate lookup failed: %s", exc)
                st.error(str(exc))
        report = st.session_state.get("drive_pending_report")
        if report:
            st.dataframe(pd.DataFrame(report), width="stretch", hide_index=True)

    st.sidebar.markdown("**Filtrar por estado**")
    filter_opt = st.sidebar.radio(
        "Estado",
        options=[
            "Cola de trabajo",
            "Todos",
            "Pendientes",
            "Sin stock",
            "Parcial",
            "Con imagen asignada",
            "Listo FileZilla",
            "Subido FileZilla",
            "Actualizado output_csv",
            "Mapeado data_map_1",
            "Con error",
        ],
        index=0,
        label_visibility="collapsed",
    )

    search_q = st.sidebar.text_input("Buscar SKU o nombre", value="", key='sidebar_search')
    all_products = st.session_state.loader.get_all_products()
    work_queue_skus = {product["SKU"] for product in st.session_state.loader.get_work_queue()}

    def matches_search(p: dict, q: str) -> bool:
        if not q:
            return True
        ql = q.lower()
        return ql in p.get('SKU', '').lower() or ql in p.get('PRODUCTO', '').lower()

    display_products = []
    for p in all_products:
        sku = p['SKU']
        prod_status = get_product_status(sku)
        estado = prod_status["estado"]
        status = prod_status["status"]

        if filter_opt == 'Cola de trabajo':
            ok = sku in work_queue_skus
        elif filter_opt == 'Todos':
            ok = True
        elif filter_opt == 'Pendientes':
            ok = (status == 'pendiente')
        elif filter_opt == 'Sin stock':
            ok = (status == 'sin_stock')
        elif filter_opt == 'Parcial':
            ok = (status == 'parcial')
        elif filter_opt == 'Con imagen asignada':
            ok = (status == 'imagenes_generadas')
        elif filter_opt == 'Listo FileZilla':
            ok = (status == 'listo_filezilla')
        elif filter_opt == 'Subido FileZilla':
            ok = (status == 'subido_filezilla')
        elif filter_opt == 'Actualizado output_csv':
            ok = (status == 'actualizado_output_csv')
        elif filter_opt == 'Mapeado data_map_1':
            ok = (status == 'mapeado_data_map_1')
        elif filter_opt == 'Con error':
            ok = (status == 'error')
        else:
            ok = True

        if ok and matches_search(p, search_q):
            display_products.append((p, prod_status))

    st.sidebar.write(f"**Resultados: {len(display_products)}**")

    for p, prod_status in display_products:
        sku = p['SKU']
        name = p['PRODUCTO']
        visible_status = prod_status["status"]
        badge = {
            "pendiente": "",
            "sin_stock": "[SIN STOCK] ",
            "parcial": "[P] ",
            "imagenes_generadas": "[IMG] ",
            "listo_filezilla": "[LISTO] ",
            "subido_filezilla": "[SUBIDO] ",
            "actualizado_output_csv": "[CSV] ",
            "mapeado_data_map_1": "[MAP] ",
            "error": "[ERROR] ",
        }.get(visible_status, "")
        label = f"{badge}{sku} - {name[:42]}"
        if st.sidebar.button(label, key=f"sid_{sku}", width="stretch"):
            if st.session_state.selected_sku != sku:
                clear_product_transient_state()
            st.session_state.selected_sku = sku
            st.rerun()


# ============ CONTENIDO PRINCIPAL ============
def render_main_content():
    """Render main content area."""
    if st.session_state.selected_sku is None:
        st.info("👈 Seleccioná un producto de la lista lateral")
        return
    
    sku = st.session_state.selected_sku
    if st.session_state.get("active_sku_guard") != sku:
        clear_product_transient_state()
        st.session_state.active_sku_guard = sku

    prod_status = get_product_status(sku)
    
    if prod_status["product"] is None:
        st.error(f"Producto no encontrado: {sku}")
        return
    
    product = prod_status["product"]
    
    # ============ Encabezado ============
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.title(f"🖼️ {product['PRODUCTO']}")
        st.write(f"**SKU:** {product['SKU']}")
        # Editable temporary BUSQUEDA (not changing CSV unless saved)
        temp_busqueda_key = f"busqueda_edit_{sku}"
        if temp_busqueda_key not in st.session_state:
            st.session_state[temp_busqueda_key] = prod_status["estado"].get(
                "BUSQUEDA", product.get("BUSQUEDA", "")
            )

        st.text_input(
            "Búsqueda (editable)", key=temp_busqueda_key,
            on_change=sync_search_input, args=(sku,),
        )
    
    with col2:
        status_labels = {
            "imagenes_generadas": ("OK", "Con imagen asignada"),
            "sin_stock": ("-", "Sin stock"),
            "listo_filezilla": ("OK", "Listo FileZilla"),
            "subido_filezilla": ("OK", "Subido FileZilla"),
            "actualizado_output_csv": ("OK", "Actualizado output_csv"),
            "mapeado_data_map_1": ("OK", "Mapeado data_map_1"),
            "parcial": ("P", "Parcial"),
            "pendiente": ("...", "Pendiente"),
            "error": ("!", "Error"),
        }
        status_emoji, status_text = status_labels.get(prod_status["status"], ("...", "Pendiente"))
        st.metric("Estado", f"{status_emoji} {status_text}")
        st.caption(f"Imágenes: {prod_status['image_status']}")
    
    st.divider()

    # Action buttons for product-level operations
    action_col1, action_col2, action_col3, action_col4 = st.columns([1,1,1,1])
    with action_col1:
        if st.button("💾 Guardar producto", width="stretch"):
            estado = st.session_state.storage.get_product_estado(sku)
            estado['BUSQUEDA'] = st.session_state.get(temp_busqueda_key, product.get('BUSQUEDA', ''))
            st.session_state.storage.update_product_estado(sku, estado)
            # Persist candidatos if present
            if (
                st.session_state.search_results
                and st.session_state.get("search_results_sku") == sku
            ):
                st.session_state.storage.save_candidatos_for_sku(sku, st.session_state.search_results)
            st.session_state.audit.record("save_product", sku, {"search": estado.get("BUSQUEDA", "")})
            st.success("✅ Producto guardado")

    with action_col2:
        if st.button("Listo FileZilla", width="stretch", disabled=prod_status["local_image_status"] != "imagenes_generadas"):
            estado = st.session_state.storage.get_product_estado(sku)
            estado['workflow_status'] = 'listo_filezilla'
            st.session_state.storage.update_product_estado(sku, estado)
            st.session_state.audit.record("mark_ready_filezilla", sku)
            st.success("Producto listo para subir por FileZilla")

    with action_col3:
        if st.button("Confirmar subido", width="stretch", disabled=prod_status["status"] not in {"listo_filezilla", "subido_filezilla"}):
            estado = st.session_state.storage.get_product_estado(sku)
            estado['workflow_status'] = 'subido_filezilla'
            estado['filezilla_uploaded'] = True
            st.session_state.storage.update_product_estado(sku, estado)
            st.session_state.audit.record("mark_uploaded_filezilla", sku)
            st.success("Subida manual confirmada")

    with action_col4:
        if st.button("Marcar error", width="stretch"):
            estado = st.session_state.storage.get_product_estado(sku)
            estado['workflow_status'] = 'error'
            st.session_state.storage.update_product_estado(sku, estado)
            st.session_state.audit.record("mark_error", sku)
            st.error("Producto marcado con error")
    
    # ============ Secciones de Carga ============
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🔍 Buscar online",
        "📤 Subir archivo",
        "🔗 Pegar URL",
        "☁️ Google Drive",
        "👁️ Previsualización"
    ])
    
    # --- Tab 1: Buscar Online ---
    with tab1:
        st.subheader("Buscar imágenes con DuckDuckGo")
        search_term = st.text_input(
            "Término de búsqueda",
            value=st.session_state.get(
                temp_busqueda_key, product.get("BUSQUEDA", "")
            ),
            key=f"search_input_{sku}",
        )

        # Selector de profundidad
        depth_label = st.radio(
            "Profundidad de búsqueda",
            options=['Búsqueda rápida', 'Búsqueda amplia', 'Búsqueda profunda'],
            index=0,
            horizontal=True,
            key=f"search_depth_{sku}",
        )
        depth_map = {'Búsqueda rápida': 1, 'Búsqueda amplia': 3, 'Búsqueda profunda': 5}
        depth = depth_map.get(depth_label, 1)

        col1, col2 = st.columns([3, 1])
        
        with col1:
            if st.button("🔍 Buscar imágenes", width="stretch"):
                st.session_state.search_results = []
                st.session_state.search_results_sku = None
                if (st.session_state.current_preview or {}).get("origin") == "online":
                    st.session_state.current_preview = None
                clean_query = st.session_state.searcher.sanitize_query(search_term)
                if not clean_query:
                    st.warning("Ingresá un término de búsqueda.")
                else:
                    with st.spinner("Buscando imágenes..."):
                        try:
                            cache_key = (
                                f"{SEARCH_CACHE_VERSION}|{sku}|"
                                f"{clean_query.lower()}|depth={depth}"
                            )
                            cached = st.session_state.storage.get_cached_images(cache_key)
                            results = cached or st.session_state.searcher.search_product_images(
                                product["PRODUCTO"], search_term, depth=depth
                            )
                            st.session_state.search_results = results or []
                            st.session_state.search_results_sku = sku
                            if results:
                                if cached:
                                    st.info(f"Resultados del caché ({len(results)} imágenes)")
                                else:
                                    st.session_state.storage.cache_search_results(cache_key, results)
                                    st.session_state.storage.save_candidatos_for_sku(sku, results)
                                    st.success(f"Encontradas {len(results)} imágenes")
                            else:
                                st.warning("No se encontraron imágenes")
                        except Exception as exc:
                            logger.warning("Image search failed. sku=%s error=%s", sku, exc)
                            st.error("No se pudo completar la búsqueda. Volvé a intentar.")
        
        with col2:
            if st.button("🔄 Limpiar", width="stretch"):
                st.session_state.search_results = []
                st.session_state.search_results_sku = None
                st.rerun()

        preview_slot = st.container()

        # --- Mostrar resultados ---
        if (
            st.session_state.search_results
            and st.session_state.get("search_results_sku") == sku
        ):
            st.subheader(f"Candidatos ({len(st.session_state.search_results)})")
            
            # Grid de imÃ¡genes
            cols_per_row = 4
            results = st.session_state.search_results
            candidate_urls = tuple(
                result.get("image_url") or result.get("url") or ""
                for result in results
                if result.get("image_url") or result.get("url")
            )
            with st.spinner("Preparando previsualizaciones seguras..."):
                preview_images = cached_candidate_previews(candidate_urls)
            
            for i in range(0, len(results), cols_per_row):
                cols = st.columns(cols_per_row)
                
                for col_idx, col in enumerate(cols):
                    result_idx = i + col_idx
                    if result_idx >= len(results):
                        break
                    
                    result = results[result_idx]
                    
                    with col:
                        try:
                            url = result.get('image_url') or result.get('url') or ''
                            candidate_id = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
                            preview_payload = preview_images.get(url)
                            if preview_payload:
                                st.image(preview_payload, width="stretch")
                            else:
                                st.warning(
                                    "El sitio bloqueó la descarga automática o la imagen "
                                    "ya no existe. Abrí la fuente y, si sirve, guardala "
                                    "para usar «Subir archivo»."
                                )

                            st.caption(f"📌 {result['title'][:50]}")
                            st.caption(f"Fuente: {result.get('source', '')}")
                            st.caption(f"Score: {result.get('score', 0)}")

                            # URL and actions
                            if url:
                                source_page = result.get('page_url') or url
                                st.markdown(f"[Abrir fuente]({source_page})")
                                copy_value = html.escape(json.dumps(url), quote=True)
                                st.iframe(
                                    '<button type="button" onclick="navigator.clipboard.writeText('
                                    + copy_value
                                    + ').then(() =&gt; this.textContent=\'URL copiada\')'
                                    + '.catch(() =&gt; this.textContent=\'Copiá desde el campo URL\')'
                                    + '">Copiar URL</button>',
                                    height=40,
                                )
                                st.text_input(
                                    "URL",
                                    value=url,
                                    key=f"online_{sku}_url_input_{result_idx}_{candidate_id}",
                                )
                            
                            # Botones de acciÃ³n
                            col1, col2, col3, col4 = st.columns([1,1,1,1])
                            
                            for btn_col, variant in zip([col1, col2, col3, col4], ["sku_1", "sku_2", "sku_3", "sku_4"]):
                                with btn_col:
                                    if st.button(
                                        f"Usar como {variant[-1]}",
                                        key=f"online_{sku}_img_{result_idx}_{candidate_id}_{variant}",
                                        width="stretch",
                                        disabled=not bool(preview_payload),
                                    ):
                                        ok = download_and_process_image(url, sku, variant)
                                        if not ok:
                                            st.warning("No se pudo preparar la previsualización")
                                        else:
                                            st.success(
                                                "Imagen preparada. Revisala en el editor "
                                                "que aparece arriba de los candidatos."
                                            )

                        except Exception as e:
                            st.warning(f"Error mostrando imagen: {str(e)[:50]}")

        # The slot was declared above the grid so the editor remains visible
        # after choosing a candidate, even with many search results.
        with preview_slot:
            if st.session_state.current_preview:
                st.divider()
                render_preview_controls("online")

        # --- ImÃ¡genes elegidas ---
        st.divider()
        st.subheader("Imágenes elegidas")
        display_image_preview(sku, "online")
    
    # --- Tab 2: Subir Archivo ---
    with tab2:
        st.subheader("Subir imagen desde tu PC")
        
        uploaded_file = st.file_uploader(
            "Selecciona una imagen",
            type=["jpg", "jpeg", "png", "webp"],
            key=f"upload_{sku}_file_uploader"
        )
        
        if uploaded_file:
            from PIL import Image

            try:
                image = Image.open(uploaded_file)
                image.load()
            except Exception as exc:
                logger.warning("Uploaded image could not be opened. sku=%s error=%s", sku, exc)
                st.error(f"No se pudo abrir la imagen subida: {exc}")
                return
            st.image(image, caption="Imagen seleccionada", width="stretch")

            # Prepare preview state for uploaded image
            upload_variant = st.radio(
                "Guardar como",
                ["sku_1", "sku_2", "sku_3", "sku_4"],
                horizontal=True,
                key=f"upload_{sku}_variant",
            )
            col_p, col_action = st.columns([3, 1])
            with col_action:
                if st.button(
                    "Preparar previsualización",
                    key=f"upload_{sku}_prepare",
                ):
                    if st.session_state.get("selected_sku") != sku:
                        st.error("El producto activo cambió. Volvé a preparar la imagen subida.")
                        return
                    st.session_state.current_preview = {
                        'pil': image,
                        'sku': sku,
                        'variant': upload_variant,
                        'source_url': 'uploaded',
                        'scale': DEFAULT_PRODUCT_SCALE,
                        'offset_x': 0,
                        'offset_y': 0,
                        'origin': 'upload',
                    }

            if st.session_state.current_preview:
                render_preview_controls("upload")
    
    # --- Tab 3: Pegar URL ---
    with tab3:
        st.subheader("Descargar desde URL")
        
        url_input = st.text_input(
            "Pega la URL de la imagen",
            placeholder="https://...",
            key=f"url_{sku}_input",
        )
        
        if url_input:
            col1, col2, col3, col4 = st.columns(4)
            
            for btn_col, variant in zip([col1, col2, col3, col4], ["sku_1", "sku_2", "sku_3", "sku_4"]):
                with btn_col:
                    if st.button(
                        f"Descargar como {variant[-1]}",
                        key=f"url_{sku}_{variant}",
                        width="stretch",
                    ):
                        download_and_process_image(
                            url_input, sku, variant, origin="url"
                        )
        if st.session_state.current_preview:
            render_preview_controls("url")
    
    # --- Tab 4: Google Drive ---
    with tab4:
        st.subheader("Imágenes disponibles en Google Drive")
        credentials = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
        folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")
        if not credentials or not Path(credentials).is_file() or not folder_id:
            st.info(
                "Configurá GOOGLE_APPLICATION_CREDENTIALS y GOOGLE_DRIVE_FOLDER_ID "
                "para buscar imágenes en la carpeta compartida."
            )
        else:
            try:
                drive_context = (
                    sku, credentials, folder_id,
                    st.session_state.get(temp_busqueda_key, product.get("BUSQUEDA", "")),
                )
                if st.session_state.get("drive_result_context") != drive_context:
                    st.session_state.drive_matches = None
                    st.session_state.drive_previews = {}
                    st.session_state.drive_result_context = drive_context
                page_key = f"drive_{sku}_page"
                if st.button("Buscar archivos en Drive", key=f"drive_{sku}_search"):
                    st.session_state.drive_matches = None
                    st.session_state.drive_previews = {}
                    st.session_state.pop(page_key, None)
                    drive_files = cached_drive_files(credentials, folder_id)
                    st.session_state.drive_matches = GoogleDriveGateway.match_files(
                        drive_files, sku, drive_context[-1],
                    )
                drive_matches = st.session_state.drive_matches
                if drive_matches is None:
                    st.info("Pulsá Buscar archivos en Drive para consultar este producto.")
                elif not drive_matches:
                    st.info("No se encontraron archivos para este producto en Drive.")
                else:
                    st.caption(f"{len(drive_matches)} archivo(s) coincidente(s)")
                    page = st.selectbox(
                        "Página de Drive",
                        range(1, (len(drive_matches) + 3) // 4 + 1),
                        key=page_key,
                    )
                    row_start = (page - 1) * 4
                    page_items = drive_matches[row_start:row_start + 4]
                    if st.button("Cargar previsualizaciones de esta página", key=f"drive_{sku}_load_page"):
                        with st.spinner("Cargando hasta cuatro previsualizaciones…"):
                            with ThreadPoolExecutor(max_workers=4) as executor:
                                futures = {
                                    executor.submit(cached_drive_preview, credentials, folder_id, item["id"]): item["id"]
                                    for item in page_items
                                }
                                for future in as_completed(futures):
                                    st.session_state.drive_previews[futures[future]] = future.result()
                    if page_items:
                        columns = st.columns(4)
                        for column, item in zip(columns, page_items):
                            with column:
                                preview_payload = st.session_state.drive_previews.get(item["id"])
                                if preview_payload:
                                    st.image(preview_payload, width="stretch")
                                elif item["id"] in st.session_state.drive_previews:
                                    st.warning("No se pudo cargar la previsualización desde Drive.")
                                else:
                                    st.caption("Previsualización pendiente de carga.")
                                st.write(item.get("name", "Sin nombre"))
                                st.caption(f"Carpeta: {folder_id}")
                                st.caption(f"Coincidencia: {item.get('match_score', 0):.0%}")
                                variant = st.selectbox(
                                    "Usar como",
                                    ["sku_1", "sku_2", "sku_3", "sku_4"],
                                    key=f"drive_{sku}_variant_{item['id']}",
                                )
                                if st.button(
                                    f"Preparar {variant[-1]}",
                                    key=f"drive_{sku}_use_{item['id']}",
                                    width="stretch",
                                    disabled=not bool(preview_payload),
                                ):
                                    prepare_drive_image(item["id"], sku, variant)
                if st.session_state.current_preview:
                    render_preview_controls("drive")
            except (DriveConfigurationError, DriveAccessError) as exc:
                logger.warning("Google Drive lookup failed: %s", exc)
                st.error(str(exc))

    # --- Tab 5: Previsualización ---
    with tab5:
        st.subheader("Imágenes aprobadas para este SKU")
        display_image_preview(sku, "approved")
        st.markdown("**Archivos locales requeridos para pasar a FileZilla**")
        req_col1, req_col2 = st.columns(2)
        req_col1.write(f"Imagen principal: {'OK' if prod_status['inventory'].get('sku_1') else 'Falta'}")
        req_col2.write(f"Miniatura: {'OK' if prod_status['inventory'].get('mini') else 'Falta'}")
        assigned = prod_status.get("assigned_inventory", {})
        if assigned.get("sku_1") or assigned.get("mini"):
            st.caption(
                "Este producto ya tiene imágenes asignadas en Sheets: "
                f"principal={assigned.get('sku_1') or 'sin dato'}, "
                f"mini={assigned.get('mini') or 'sin dato'}."
            )

        if st.button(
            "Abrir carpeta de imagenes",
            key=f"approved_{sku}_open_folder",
            width="stretch",
        ):
            images_path = get_images_dir().resolve()
            try:
                system = platform.system()
                if system == "Windows":
                    os.startfile(images_path)
                elif system == "Darwin":
                    subprocess.run(["open", str(images_path)], check=True)
                else:
                    subprocess.run(["xdg-open", str(images_path)], check=True)
            except Exception as exc:
                st.error(f"No se pudo abrir la carpeta: {exc}")


def generate_pendientes_csv():
    """Generate CSV with pending products."""
    pendientes = get_products_by_status("pendiente")
    
    if not pendientes:
        return None
    
    df = pd.DataFrame(pendientes)
    
    # Guardar a archivo
    output_path = get_output_dir() / "pendientes.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    
    return df


def get_exportable_products() -> list:
    """Products confirmed as uploaded and ready to update spreadsheet data."""
    products = []
    for product in st.session_state.loader.get_all_products():
        status = get_product_status(product["SKU"])
        if status["status"] in {"subido_filezilla", "actualizado_output_csv", "mapeado_data_map_1"}:
            products.append(product)
    return products


def generate_spreadsheet_exports():
    """Generate CSV files for output_csv and data_map_1 manual review/import."""
    products = get_exportable_products()
    if not products:
        return None, None

    estados = st.session_state.storage.load_estado()
    output_df = export_output_csv_updates(
        products,
        estados,
        get_output_dir() / "output_csv_updates.csv",
    )
    data_map_df = export_data_map_1(
        products,
        estados,
        get_output_dir() / "data_map_1_ready.csv",
    )
    st.session_state.audit.record("generate_spreadsheet_exports", details={"rows": len(products)})
    return output_df, data_map_df


SHEET_ALIASES = {
    "sku": ["SKU"],
    "Miniatura": ["Miniatura", "Miniatura (300X300)"],
    "Imagen 1": ["Imagen 1", "Foto 1", "Foto 1 (1200x1200)"],
    "Imagen 2": ["Imagen 2", "Foto 2"],
    "Imagen 3": ["Imagen 3", "Foto 3"],
    "Imagen 4": ["Imagen 4", "Foto 4"],
}


def render_sheets_write_panel():
    """Preview exact cell writes; writing remains impossible before FileZilla confirmation."""
    if not (
        os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID")
        and os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        and Path(os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")).is_file()
    ):
        return
    with st.expander("Actualizar Google Sheets (con vista previa)"):
        products = get_exportable_products()
        image_fields = ("mini", "sku_1", "sku_2", "sku_3", "sku_4")
        target = (
            os.environ["GOOGLE_SHEETS_SPREADSHEET_ID"],
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"],
            os.getenv("OUTPUT_WORKSHEET", "output_csv"),
        )
        st.caption(
            f"{len(products)} productos confirmados como subidos por FileZilla."
        )
        if st.button("Preparar vista previa", disabled=not products):
            for key in ("sheet_gateway", "sheet_snapshot", "sheet_target"):
                st.session_state.pop(key, None)
            st.session_state.sheet_changes = []
            estados = st.session_state.storage.load_estado()
            updates = []
            for product in products:
                state = estados.get(product["SKU"], {})
                updates.append(
                    {
                        "SKU": product["SKU"],
                        "Miniatura": state.get("mini") or "",
                        "Imagen 1": state.get("sku_1") or "",
                        "Imagen 2": state.get("sku_2") or "",
                        "Imagen 3": state.get("sku_3") or "",
                        "Imagen 4": state.get("sku_4") or "",
                    }
                )
            try:
                gateway = GoogleSheetsGateway(
                    os.environ["GOOGLE_SHEETS_SPREADSHEET_ID"],
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"],
                )
                changes = gateway.preview_changes(
                    os.getenv("OUTPUT_WORKSHEET", "output_csv"),
                    updates,
                    SHEET_ALIASES,
                )
                st.session_state.sheet_gateway = gateway
                st.session_state.sheet_changes = changes
                st.session_state.sheet_target = target
                st.session_state.sheet_snapshot = {
                    change.sku: tuple(estados.get(change.sku, {}).get(f) or "" for f in image_fields)
                    for change in changes
                }
            except Exception as exc:
                st.error(f"No se pudo crear la vista previa: {exc}")

        changes = st.session_state.get("sheet_changes", [])
        if changes:
            st.dataframe(
                pd.DataFrame([change.__dict__ for change in changes]),
                width="stretch",
            )
            overwrite = st.checkbox(
                "Confirmo que deseo sobrescribir celdas que ya tengan contenido"
            )
            if st.button("Aplicar cambios mostrados"):
                try:
                    affected_skus = {change.sku for change in changes}
                    available_skus = {product["SKU"] for product in products}
                    current = st.session_state.storage.load_estado()
                    snapshot = st.session_state.get("sheet_snapshot", {})
                    if (
                        st.session_state.get("sheet_target") != target
                        or not affected_skus.issubset(available_skus)
                        or any(
                            snapshot.get(sku) != tuple(current.get(sku, {}).get(f) or "" for f in image_fields)
                            for sku in affected_skus
                        )
                    ):
                        raise SheetsConflictError(
                            "Los datos locales o el destino cambiaron. Generá otra vista previa."
                        )
                    count = st.session_state.sheet_gateway.apply_changes(
                        changes, allow_overwrite=overwrite
                    )
                    st.session_state.database.audit(
                        "sheets_apply", details={"cells": count}
                    )
                    for sku in sorted(affected_skus):
                        estado = st.session_state.storage.get_product_estado(sku)
                        estado["workflow_status"] = "actualizado_output_csv"
                        estado["output_csv_updated"] = True
                        st.session_state.storage.update_product_estado(sku, estado)
                    st.success(f"{count} celdas actualizadas")
                    st.session_state.sheet_changes = []
                except SheetsConflictError as exc:
                    st.error(f"Conflicto: {exc}")
                except Exception as exc:
                    st.error(f"No se pudo escribir: {exc}")


# ============ MAIN ============
def main():
    """Main application function."""
    if CONFIG_ERRORS:
        for error in CONFIG_ERRORS:
            st.error(error)
        return
    init_session_state()
    all_products = st.session_state.loader.get_all_products()
    refresh_status_index()
    
    # Render sidebar
    render_sidebar()
    
    # Render main content
    render_main_content()
    
    # ============ Footer con EstadÃ­sticas ============
    st.divider()
    
    imagenes_asignadas = get_products_by_status("imagenes_generadas")
    parciales = get_products_by_status("parcial")
    pendientes = get_products_by_status("pendiente")
    exportables = get_exportable_products()
    total_products = max(len(all_products), 1)
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("Total Productos", len(all_products))
    
    with col2:
        st.metric("Con imagen asignada", len(imagenes_asignadas), f"{len(imagenes_asignadas)*100//total_products}%")
    
    with col3:
        st.metric("🟡 Parciales", len(parciales), f"{len(parciales)*100//total_products}%")
    
    with col4:
        st.metric("⏳ Pendientes", len(pendientes), f"{len(pendientes)*100//total_products}%")
    
    with col5:
        st.metric("Listos para Sheets", len(exportables))

    export_col1, export_col2 = st.columns(2)
    with export_col1:
        if st.button("Generar pendientes.csv"):
            df = generate_pendientes_csv()
            if df is not None:
                st.success(f"✅ CSV generado con {len(df)} productos pendientes")
            else:
                st.info("No hay productos pendientes")
    with export_col2:
        if st.button("Generar CSV para output_csv y data_map_1"):
            output_df, data_map_df = generate_spreadsheet_exports()
            if output_df is None:
                st.warning("No hay productos confirmados como subidos por FileZilla")
            else:
                st.success(f"Exports generados con {len(output_df)} productos")

    with st.expander("Historial reciente"):
        events = st.session_state.audit.tail(25)
        if not events:
            st.caption("Todavia no hay acciones registradas.")
        else:
            st.dataframe(pd.DataFrame(events), width="stretch")

    render_sheets_write_panel()


if __name__ == "__main__":
    main()

