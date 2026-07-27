"""Read-only Google Drive image discovery using the Sheets service account."""

from __future__ import annotations

import io
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from PIL import Image, ImageOps


DRIVE_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"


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
    ):
        if not folder_id:
            raise DriveConfigurationError("Falta GOOGLE_DRIVE_FOLDER_ID.")
        self.folder_id = folder_id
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
            self.service = build(
                "drive", "v3", credentials=credentials, cache_discovery=False
            )
        except Exception as exc:
            raise DriveConfigurationError(
                "No se pudieron cargar las credenciales de Google Drive."
            ) from exc

    def list_images(self, page_size: int = 100) -> List[Dict[str, str]]:
        files: List[Dict[str, str]] = []
        token: Optional[str] = None
        query = (
            f"'{self.folder_id}' in parents and trashed = false "
            "and mimeType contains 'image/'"
        )
        try:
            while True:
                response = (
                    self.service.files()
                    .list(
                        q=query,
                        spaces="drive",
                        fields="nextPageToken, files(id,name,mimeType,parents,thumbnailLink,size)",
                        pageSize=min(max(page_size, 1), 1000),
                        pageToken=token,
                    )
                    .execute()
                )
                files.extend(response.get("files", []))
                token = response.get("nextPageToken")
                if not token:
                    return files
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
        try:
            request = self.service.files().get_media(fileId=file_id)
            buffer = io.BytesIO()
            downloader = MediaIoBaseDownload(buffer, request, chunksize=1024 * 1024)
            done = False
            while not done:
                _, done = downloader.next_chunk()
                if buffer.tell() > max_bytes:
                    raise DriveAccessError("La imagen de Drive supera el límite de 25 MB.")
            buffer.seek(0)
            image = Image.open(buffer)
            image.load()
            return ImageOps.exif_transpose(image)
        except DriveAccessError:
            raise
        except Exception as exc:
            raise DriveAccessError("No se pudo descargar la imagen desde Drive.") from exc
