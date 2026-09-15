from src.database import Database


def test_saved_search_survives_database_reopen_and_workflow_updates(tmp_path):
    path = str(tmp_path / "test.db")
    database = Database(path)
    database.upsert_workflow("A", {"BUSQUEDA": "Philips 221V8 oficial", "notas": "primera"})
    reopened = Database(path)
    assert reopened.get_workflow("A")["BUSQUEDA"] == "Philips 221V8 oficial"
    reopened.upsert_workflow("A", {"notas": "segunda"})
    assert Database(path).load_workflow()["A"]["BUSQUEDA"] == "Philips 221V8 oficial"
    reopened.upsert_workflow("A", {"BUSQUEDA": ""})
    assert Database(path).get_workflow("A")["BUSQUEDA"] == ""


def test_existing_database_schema_upgrade_preserves_workflow(tmp_path):
    path = str(tmp_path / "test.db")
    database = Database(path)
    database.upsert_workflow("A", {"status": "subido_filezilla", "filezilla_uploaded": True})
    before = database.get_workflow("A")
    with database.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(workflow)")}
        if "search_term" in columns:
            connection.execute("ALTER TABLE workflow DROP COLUMN search_term")
    upgraded = Database(path)
    assert upgraded.get_workflow("A") == before
    assert "BUSQUEDA" not in upgraded.get_workflow("A")
    upgraded.upsert_workflow("A", {**before, "BUSQUEDA": "consulta guardada"})
    assert Database(path).get_workflow("A")["BUSQUEDA"] == "consulta guardada"
    assert Database(path).get_workflow("A")["filezilla_uploaded"] is True


def test_legacy_search_is_imported_for_absent_sku(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    legacy = tmp_path / "legacy.json"
    legacy.write_text('{"A": {"BUSQUEDA": "legacy query"}}', encoding="utf-8")
    assert database.migrate_legacy_json(legacy) == 1
    assert database.get_workflow("A")["BUSQUEDA"] == "legacy query"
