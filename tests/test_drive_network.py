import io
import json
from unittest.mock import MagicMock

import httplib2
import pytest
from googleapiclient.errors import HttpError
from PIL import Image

import src.google_drive as drive


def http_error(status, reason="backendError"):
    response = httplib2.Response({"status": str(status)})
    content = json.dumps({"error": {"errors": [{"reason": reason}]}}).encode()
    return HttpError(response, content)


@pytest.fixture
def fake_clock(monkeypatch):
    elapsed = [0.0]
    monkeypatch.setattr(drive, "monotonic", lambda: elapsed[0], raising=False)
    monkeypatch.setattr(drive, "sleep", lambda seconds: elapsed.__setitem__(0, elapsed[0] + seconds), raising=False)
    return elapsed


@pytest.mark.parametrize("error", [http_error(503), http_error(429), http_error(403, "rateLimitExceeded"), TimeoutError("timeout"), ConnectionResetError("reset")])
def test_listing_retries_transient_errors_and_keeps_pagination(error, fake_clock):
    service = MagicMock()
    execute = service.files.return_value.list.return_value.execute
    execute.side_effect = [error, {"files": [{"id": "1"}], "nextPageToken": "page2"}, {"files": [{"id": "2"}]}]
    gateway = drive.GoogleDriveGateway("", "folder", service=service)
    assert gateway.list_images() == [{"id": "1"}, {"id": "2"}]
    assert execute.call_count == 3
    assert service.files.return_value.list.call_count == 2
    assert service.files.return_value.list.call_args.kwargs["pageToken"] == "page2"


def test_permission_denied_is_not_retried(fake_clock):
    service = MagicMock()
    execute = service.files.return_value.list.return_value.execute
    execute.side_effect = http_error(403, "insufficientPermissions")
    gateway = drive.GoogleDriveGateway("", "folder", service=service)
    with pytest.raises(drive.DriveAccessError, match="compartida"):
        gateway.list_images()
    assert execute.call_count == 1
    assert fake_clock[0] == 0


def test_transient_failure_stops_at_attempt_limit(fake_clock):
    service = MagicMock()
    execute = service.files.return_value.list.return_value.execute
    execute.side_effect = TimeoutError("timeout")
    gateway = drive.GoogleDriveGateway("", "folder", service=service)
    with pytest.raises(drive.DriveAccessError, match="Reintent"):
        gateway.list_images()
    assert execute.call_count == 3
    assert fake_clock[0] <= 2


def test_operation_budget_spans_all_pages(fake_clock):
    service = MagicMock()
    execute = service.files.return_value.list.return_value.execute

    def next_page(**kwargs):
        fake_clock[0] += 2
        return {"files": [{"id": "1"}], "nextPageToken": "more"}

    execute.side_effect = next_page
    gateway = drive.GoogleDriveGateway("", "folder", service=service, operation_timeout_seconds=3)
    with pytest.raises(drive.DriveAccessError, match="tiempo"):
        gateway.list_images()
    assert execute.call_count == 2


def test_retry_is_not_started_after_budget_expired(fake_clock):
    service = MagicMock()
    execute = service.files.return_value.list.return_value.execute

    def timed_out(**kwargs):
        fake_clock[0] += 3
        raise TimeoutError("timeout")

    execute.side_effect = timed_out
    gateway = drive.GoogleDriveGateway("", "folder", service=service, operation_timeout_seconds=3)
    with pytest.raises(drive.DriveAccessError, match="tiempo"):
        gateway.list_images()
    assert execute.call_count == 1


def test_downloading_retries_failed_chunk_and_applies_exif(fake_clock, monkeypatch):
    content = io.BytesIO()
    source = Image.new("RGB", (800, 400), "blue")
    exif = Image.Exif()
    exif[274] = 6
    source.save(content, format="JPEG", exif=exif)
    attempts = []

    class FakeDownload:
        def __init__(self, buffer, request, chunksize):
            self.buffer = buffer

        def next_chunk(self, **kwargs):
            attempts.append(kwargs)
            if len(attempts) == 1:
                raise http_error(503)
            self.buffer.write(content.getvalue())
            return None, True

    monkeypatch.setattr(drive, "MediaIoBaseDownload", FakeDownload)
    gateway = drive.GoogleDriveGateway("", "folder", service=MagicMock())
    result = gateway.download_image("file")
    assert result.size == (400, 800)
    assert len(attempts) == 2


def test_download_budget_is_shared_across_chunks(fake_clock, monkeypatch):
    attempts = []

    class NeverEndingDownload:
        def __init__(self, buffer, request, chunksize):
            self.buffer = buffer

        def next_chunk(self, **kwargs):
            attempts.append(1)
            fake_clock[0] += 2
            self.buffer.write(b"x")
            return None, False

    monkeypatch.setattr(drive, "MediaIoBaseDownload", NeverEndingDownload)
    gateway = drive.GoogleDriveGateway("", "folder", service=MagicMock(), operation_timeout_seconds=3)
    with pytest.raises(drive.DriveAccessError, match="tiempo"):
        gateway.download_image("file")
    assert len(attempts) == 2


def test_download_size_limit_is_still_enforced(fake_clock, monkeypatch):
    class OversizedDownload:
        def __init__(self, buffer, request, chunksize):
            self.buffer = buffer

        def next_chunk(self, **kwargs):
            self.buffer.write(b"x" * 50)
            return None, True

    monkeypatch.setattr(drive, "MediaIoBaseDownload", OversizedDownload)
    gateway = drive.GoogleDriveGateway("", "folder", service=MagicMock())
    with pytest.raises(drive.DriveAccessError, match="límite"):
        gateway.download_image("file", max_bytes=40)


def test_real_client_has_explicit_timeout_and_readonly_scope(tmp_path, monkeypatch):
    credentials = tmp_path / "fake-credentials.json"
    credentials.write_text("{}", encoding="utf-8")
    load_credentials = MagicMock()
    build = MagicMock()
    monkeypatch.setattr(drive.service_account.Credentials, "from_service_account_file", load_credentials)
    monkeypatch.setattr(drive, "build", build)
    drive.GoogleDriveGateway(str(credentials), "folder")
    assert load_credentials.call_args.kwargs["scopes"] == [drive.DRIVE_READONLY_SCOPE]
    transport = build.call_args.kwargs["http"]
    assert transport.timeout == 10
