"""Read-only Google Drive image discovery using the Sheets service account."""

from __future__ import annotations

import io
import json
import re
import socket
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from time import monotonic, sleep
from typing import Callable, Dict, Iterable, List, Optional, TypeVar

import httplib2
from google.auth.exceptions import TransportError
from google.oauth2 import service_account
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload
from PIL import Image, ImageOps


DRIVE_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
MAX_REQUEST_ATTEMPTS = 3
_Response = TypeVar("_Response")


class DriveConfigurationError(RuntimeError):
    pass


class DriveAccessError(RuntimeError):
    pass


def normalize_match_text(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


class GoogleDriveGateway:
    def __init__(
        self,
        credentials_file: str,
        folder_id: str,
        service=None,
        *,
        request_timeout_seconds: float = 10,
        operation_timeout_seconds: float = 30,
    ):
        if not folder_id:
            raise DriveConfigurationError("Falta GOOGLE_DRIVE_FOLDER_ID.")
        if request_timeout_seconds <= 0 or operation_timeout_seconds <= 0:
            raise DriveConfigurationError("Los tiempos de espera de Drive deben ser positivos.")
        self.folder_id = folder_id
        self.request_timeout_seconds = request_timeout_seconds
        self.operation_timeout_seconds = operation_timeout_seconds
        self._transport = None
        if service is not None:
            self.service = service
            return
        credential_path = Path(credentials_file or "")
        if not credential_path.is_file():
            raise DriveConfigurationError(
                "La ruta GOOGLE_APPLICATION_CREDENTIALS no existe o no es un archivo."
            )
        try:
            credentials = service_account.Credentials.from_service_account_file(
                str(credential_path), scopes=[DRIVE_READONLY_SCOPE]
            )
            self._transport = httplib2.Http(timeout=request_timeout_seconds)
            authorized_http = AuthorizedHttp(
                credentials, http=self._transport, max_refresh_attempts=1
            )
            self.service = build(
                "drive", "v3", http=authorized_http, cache_discovery=False
            )
        except Exception as exc:
            raise DriveConfigurationError(
                "No se pudieron cargar las credenciales de Google Drive."
            ) from exc

    @staticmethod
    def _is_transient_error(exc: Exception) -> bool:
        if isinstance(exc, HttpError):
            if exc.resp.status in {408, 429, 500, 502, 503, 504}:
                return True
            if exc.resp.status == 403:
                try:
                    errors = json.loads(exc.content).get("error", {}).get("errors", [])
                    return any(
                        error.get("reason") in {"rateLimitExceeded", "userRateLimitExceeded"}
                        for error in errors
                    )
                except (ValueError, AttributeError, TypeError):
                    return False
            return False
        return isinstance(
            exc,
            (TimeoutError, ConnectionError, socket.gaierror, httplib2.HttpLib2Error, TransportError),
        )

    @staticmethod
    def _remaining_seconds(deadline: float) -> float:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise DriveAccessError(
                "Google Drive superó el tiempo de espera. Reintentá la operación."
            )
        return remaining

    def _call_with_retry(self, call: Callable[[], _Response], deadline: float) -> _Response:
        """Share one deadline across pages/chunks and bound retry delays.

        The socket timeout bounds stalled network I/O. The operation deadline
        is checked before and after each request; it cannot cancel DNS or a
        blocking OS call already in progress.
        """
        for attempt in range(MAX_REQUEST_ATTEMPTS):
            remaining = self._remaining_seconds(deadline)
            if self._transport is not None:
                timeout = min(self.request_timeout_seconds, remaining)
                self._transport.timeout = timeout
                # httplib2 reuses established connections, whose timeout must
                # follow the remaining budget too.
                for connection in self._transport.connections.values():
                    if hasattr(connection, "timeout"):
                        connection.timeout = timeout
                    sock = getattr(connection, "sock", None)
                    if sock is not None:
                        sock.settimeout(timeout)
            try:
                result = call()
                self._remaining_seconds(deadline)
                return result
            except Exception as exc:
                if not self._is_transient_error(exc):
                    raise
                remaining = self._remaining_seconds(deadline)
                if attempt + 1 == MAX_REQUEST_ATTEMPTS:
                    raise DriveAccessError(
                        "Google Drive no respondió tras varios intentos. Reintentá en unos momentos."
                    ) from exc
                delay = 0.5 * (2 ** attempt)
                if delay >= remaining:
                    raise DriveAccessError(
                        "Google Drive superó el tiempo de espera. Reintentá la operación."
                    ) from exc
                sleep(delay)

    def list_images(self, page_size: int = 100) -> List[Dict[str, str]]:
        files: List[Dict[str, str]] = []
        token: Optional[str] = None
        query = (
            f"'{self.folder_id}' in parents and trashed = false "
            "and mimeType contains 'image/'"
        )
        deadline = monotonic() + self.operation_timeout_seconds
        try:
            while True:
                request = (
                    self.service.files()
                    .list(
                        q=query,
                        spaces="drive",
                        fields="nextPageToken, files(id,name,mimeType,parents,thumbnailLink,size)",
                        pageSize=min(max(page_size, 1), 1000),
                        pageToken=token,
                    )
                )
                response = self._call_with_retry(
                    lambda: request.execute(num_retries=0), deadline
                )
                files.extend(response.get("files", []))
                token = response.get("nextPageToken")
                if not token:
                    return files
        except DriveAccessError:
            raise
        except Exception as exc:
            raise DriveAccessError(
                "No se pudo leer la carpeta. Verificá el ID y que esté compartida con la cuenta de servicio."
            ) from exc

    @staticmethod
    def match_files(
        files: Iterable[Dict[str, str]],
        sku: str,
        search_term: str = "",
        minimum_ratio: float = 0.62,
    ) -> List[Dict[str, str]]:
        normalized_sku = normalize_match_text(sku)
        normalized_term = normalize_match_text(search_term)
        matches = []
        for item in files:
            filename = normalize_match_text(Path(item.get("name", "")).stem)
            exact_sku = bool(normalized_sku and normalized_sku in filename)
            term_ratio = (
                SequenceMatcher(None, normalized_term, filename).ratio()
                if normalized_term and filename
                else 0.0
            )
            token_overlap = bool(
                normalized_term
                and set(normalized_term.split()).intersection(filename.split())
            )
            if exact_sku or term_ratio >= minimum_ratio or (
                token_overlap and term_ratio >= 0.4
            ):
                result = dict(item)
                result["match_score"] = 1.0 if exact_sku else round(term_ratio, 3)
                matches.append(result)
        return sorted(matches, key=lambda value: value["match_score"], reverse=True)

    def download_image(self, file_id: str, max_bytes: int = 25_000_000) -> Image.Image:
        deadline = monotonic() + self.operation_timeout_seconds
        try:
            request = self.service.files().get_media(fileId=file_id)
            buffer = io.BytesIO()
            downloader = MediaIoBaseDownload(buffer, request, chunksize=1024 * 1024)
            done = False
            while not done:
                _, done = self._call_with_retry(
                    lambda: downloader.next_chunk(num_retries=0), deadline
                )
                if buffer.tell() > max_bytes:
                    raise DriveAccessError(
                        f"La imagen de Drive supera el límite de {max_bytes / 1_000_000:g} MB."
                    )
            buffer.seek(0)
            image = Image.open(buffer)
            image.load()
            return ImageOps.exif_transpose(image)
        except DriveAccessError:
            raise
        except Exception as exc:
            raise DriveAccessError("No se pudo descargar la imagen desde Drive.") from exc
