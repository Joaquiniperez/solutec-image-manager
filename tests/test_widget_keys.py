from pathlib import Path


SOURCE = Path("app.py").read_text(encoding="utf-8-sig")


def test_repeated_image_widgets_are_scoped_by_context_and_sku():
    assert 'key=f"{context}_{sku}_delete_{variant}"' in SOURCE
    assert 'key_scope = f"{context}_{sku}_{variant}"' in SOURCE
    assert 'display_image_preview(sku, "online")' in SOURCE
    assert 'display_image_preview(sku, "approved")' in SOURCE


def test_product_widgets_include_sku_in_dynamic_keys():
    required = [
        'key=f"online_{sku}_url_input_{result_idx}_{candidate_id}"',
        'key=f"online_{sku}_img_{result_idx}_{candidate_id}_{variant}"',
        'key=f"upload_{sku}_file_uploader"',
        'key=f"upload_{sku}_variant"',
        'key=f"upload_{sku}_prepare"',
        'key=f"url_{sku}_input"',
        'key=f"url_{sku}_{variant}"',
        'key=f"drive_{sku}_variant_{item[\'id\']}"',
        'key=f"drive_{sku}_use_{item[\'id\']}"',
        'key=f"approved_{sku}_open_folder"',
        'key=f"search_depth_{sku}"',
    ]
    for key_expression in required:
        assert key_expression in SOURCE


def test_known_unscoped_key_patterns_are_absent():
    forbidden = [
        'key=f"delete_{variant}"',
        'key=f"url_{variant}"',
        'key=f"img_{result_idx}_{variant}"',
        'key="file_uploader"',
        'key="upload_variant"',
        "key='prepare_upload'",
        "key='scale_slider'",
        "key='cancel_preview'",
    ]
    for key_expression in forbidden:
        assert key_expression not in SOURCE


def test_search_results_are_bound_to_active_sku():
    assert "search_results_sku" in SOURCE
    assert "clear_product_transient_state()" in SOURCE
    assert 'st.session_state.search_results_sku = sku' in SOURCE
    assert 'st.session_state.get("search_results_sku") == sku' in SOURCE


def test_save_product_persists_candidates_only_for_active_sku():
    assert (
        'st.session_state.get("search_results_sku") == sku'
        in SOURCE[SOURCE.index('"💾 Guardar producto"'): SOURCE.index("with action_col2:")]
    )


def test_preview_save_rejects_stale_sku():
    assert 'Rejected stale preview save' in SOURCE
    assert 'Rejected Drive image after SKU changed' in SOURCE
    assert 'El producto activo cambió. Volvé a preparar la imagen subida.' in SOURCE


def test_sidebar_badges_use_computed_product_status_not_local_estado_only():
    assert 'display_products.append((p, prod_status))' in SOURCE
    assert 'visible_status = prod_status["status"]' in SOURCE
    assert "visible_status = effective_status(estado.get" not in SOURCE
