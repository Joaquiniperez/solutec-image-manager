from unittest.mock import MagicMock

import pytest

from src.google_drive import (
    DriveAccessError,
    DriveConfigurationError,
    GoogleDriveGateway,
)


def test_drive_paginates_and_matches_sku():
    service = MagicMock()
    service.files.return_value.list.return_value.execute.side_effect = [
        {
            "files": [{"id": "1", "name": "ABC123_frente.jpg"}],
            "nextPageToken": "next",
        },
        {"files": [{"id": "2", "name": "otro.png"}]},
    ]
    gateway = GoogleDriveGateway("", "folder", service=service)
    files = gateway.list_images(page_size=1)
    assert len(files) == 2
    assert [item["id"] for item in gateway.match_files(files, "ABC123")] == ["1"]
    assert service.files.return_value.list.call_count == 2


def test_drive_empty_folder_is_not_an_error():
    service = MagicMock()
    service.files.return_value.list.return_value.execute.return_value = {"files": []}
    gateway = GoogleDriveGateway("", "folder", service=service)
    assert gateway.list_images() == []


def test_drive_wraps_api_errors():
    service = MagicMock()
    service.files.return_value.list.return_value.execute.side_effect = RuntimeError("secret")
    gateway = GoogleDriveGateway("", "folder", service=service)
    with pytest.raises(DriveAccessError, match="Verificá el ID"):
        gateway.list_images()


def test_drive_rejects_missing_credentials():
    with pytest.raises(DriveConfigurationError, match="no existe"):
        GoogleDriveGateway("missing.json", "folder")

