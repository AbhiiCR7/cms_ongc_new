"""Checks and stores uploaded files.

A file is accepted only if ALL of these are true:
  1. its extension is on the allowed list,
  2. its real content matches that extension (not just the name),
  3. it is not empty and not larger than the limit.
The name chosen by the user is never used as a path: files are stored under a
random name. It is then checked for viruses (app/scanning.py, MALWARE_SCAN).
"""

import errno
import hashlib
import os
import re
import uuid
import zipfile
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.config import Settings
from app.errors import ApiError
from app.scanning import MalwareFound, scan_file

PPTX_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

ALLOWED_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
    ".pptx": PPTX_TYPE,
    ".txt": "text/plain",
}
ALLOWED_LABEL = "JPG, PNG, PDF, PPTX or TXT"

# Documents attached to solutions (Day 7). Old .doc and .ppt are not accepted: they
# can hide macros and need an isolated converter first.
SOLUTION_TYPES = {
    ".pdf": "application/pdf",
    ".docx": DOCX_TYPE,
    ".pptx": PPTX_TYPE,
    ".txt": "text/plain",
}
SOLUTION_LABEL = "PDF, DOCX, PPTX or TXT"

CHUNK = 1024 * 1024
PNG_START = b"\x89PNG\r\n\x1a\n"
JPEG_START = b"\xff\xd8\xff"
# Bytes that never appear in a normal text file.
BINARY_BYTES = re.compile(rb"[\x00-\x08\x0b\x0e-\x1f\x7f]")
MAX_ZIP_ENTRIES = 5000
MAX_ZIP_UNPACKED = 500 * 1024 * 1024  # guards against "zip bombs"


@dataclass
class StoredFile:
    stored_name: str
    original_name: str
    content_type: str
    size: int
    sha256: str


def clean_filename(name: str | None) -> str:
    """Name for display and download only: no folders, no control characters."""
    name = (name or "").replace("\\", "/").split("/")[-1]
    name = re.sub(r'[\x00-\x1f\x7f<>:"|?*]', "", name).strip(" .")
    if len(name) > 150:
        stem, ext = os.path.splitext(name)
        name = stem[: 150 - len(ext)] + ext
    return name or "file"


def _is_ooxml(path: Path, folder: str) -> bool:
    """A real Office file is a zip with [Content_Types].xml and a ppt/ or word/ folder."""
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_ENTRIES:
                return False
            if sum(entry.file_size for entry in entries) > MAX_ZIP_UNPACKED:
                return False
            names = {entry.filename for entry in entries}
    except (zipfile.BadZipFile, OSError):
        return False
    return "[Content_Types].xml" in names and any(n.startswith(folder) for n in names)


def _is_text(path: Path) -> bool:
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            if BINARY_BYTES.search(chunk):
                return False
    return True


def _content_matches(content_type: str, head: bytes, path: Path) -> bool:
    if content_type == "image/png":
        return head.startswith(PNG_START)
    if content_type == "image/jpeg":
        return head.startswith(JPEG_START)
    if content_type == "application/pdf":
        return b"%PDF-" in head[:1024]
    if content_type == PPTX_TYPE:
        return _is_ooxml(path, "ppt/")
    if content_type == DOCX_TYPE:
        return _is_ooxml(path, "word/")
    return _is_text(path)


def reject(message: str) -> ApiError:
    return ApiError(400, "file_rejected", message)


def save_upload(
    upload: UploadFile,
    config: Settings,
    types: dict[str, str] = ALLOWED_TYPES,
    label: str = ALLOWED_LABEL,
) -> StoredFile:
    original_name = clean_filename(upload.filename)
    extension = os.path.splitext(original_name)[1].lower()
    content_type = types.get(extension)
    if content_type is None:
        raise reject(f"This file type is not allowed. Use {label}.")

    folder = config.upload_path
    folder.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    partial = folder / f"{token}.part"
    digest, size, head = hashlib.sha256(), 0, b""
    try:
        with partial.open("wb") as out:
            while chunk := upload.file.read(CHUNK):
                size += len(chunk)
                if size > config.max_upload_bytes:
                    raise ApiError(
                        413, "file_too_large", f"The file is larger than {config.max_upload_mb} MB."
                    )
                if not head:
                    head = chunk[:2048]
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise reject("The file is empty.")
        # Scan first: a blocked file cannot even be read by the checks below.
        scan_file(partial, config)
        if not _content_matches(content_type, head, partial):
            raise reject(f"The content of this file does not match a {extension} file.")
        stored_name = f"{token}{extension}"
        os.replace(partial, folder / stored_name)
    except OSError as error:
        with suppress(OSError):
            partial.unlink(missing_ok=True)
        # The server's own antivirus can block the file while it is being saved.
        # Windows then reports "invalid argument" or error 225 (virus found).
        if error.errno == errno.EINVAL or getattr(error, "winerror", None) == 225:
            raise MalwareFound() from None
        raise
    except BaseException:
        with suppress(OSError):
            partial.unlink(missing_ok=True)
        raise
    return StoredFile(stored_name, original_name, content_type, size, digest.hexdigest())


def stored_path(config: Settings, stored_name: str) -> Path | None:
    """Full path of a stored file, or None if it would fall outside the upload folder."""
    folder = config.upload_path
    path = (folder / stored_name).resolve()
    return path if path.parent == folder else None
