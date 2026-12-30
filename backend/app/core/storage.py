import logging
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("zenex.storage")

ALLOWED_AVATAR_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}

ALLOWED_ATTACHMENT_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MiB


def _has_valid_magic_bytes(content_type: str, data: bytes) -> bool:
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if content_type == "application/pdf":
        return data.startswith(b"%PDF-")
    if content_type == "text/plain":
        return b"\x00" not in data[:1024]
    return False


def _avatars_dir() -> Path:
    base = Path(settings.storage_local_dir).resolve() / "avatars"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _attachments_dir() -> Path:
    base = Path(settings.storage_local_dir).resolve() / "attachments"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _safe_display_filename(raw_name: str | None) -> str:
    cleaned = Path(raw_name or "attachment").name.strip()
    return cleaned[:120] or "attachment"


async def save_attachment(file: UploadFile) -> tuple[str, str, str, int]:
    """Validate and persist a message attachment. Returns (key, filename, content_type, size)."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_ATTACHMENT_TYPES:
        raise AppError(
            "Unsupported attachment type. Allowed: PNG, JPEG, WebP, PDF, TXT.",
            status_code=400,
            code="invalid_attachment_type",
        )

    data = await file.read(MAX_ATTACHMENT_BYTES + 1)
    if not data:
        raise AppError("Uploaded file is empty.", status_code=400, code="empty_file")
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise AppError(
            "Attachment exceeds maximum allowed size (5 MB).",
            status_code=413,
            code="attachment_too_large",
        )
    if not _has_valid_magic_bytes(content_type, data):
        raise AppError(
            "File contents do not match the declared file type.",
            status_code=400,
            code="invalid_file_signature",
        )

    filename = f"{uuid.uuid4().hex}{ALLOWED_ATTACHMENT_TYPES[content_type]}"
    key = f"attachments/{filename}"
    display_name = _safe_display_filename(file.filename)

    if settings.storage_backend == "local":
        target = _attachments_dir() / filename
        target.write_bytes(data)
        logger.info("Saved attachment object: %s (%d bytes)", key, len(data))
        return key, display_name, content_type, len(data)

    raise AppError(
        "Configured object storage backend is not yet connected in this environment.",
        status_code=501,
        code="storage_backend_unavailable",
    )


def resolve_local_attachment_path(storage_key: str) -> Path:
    if not storage_key.startswith("attachments/"):
        raise AppError("Invalid storage key.", status_code=400, code="invalid_filename")
    filename = storage_key.split("/", 1)[1]
    if "/" in filename or "\\" in filename or ".." in filename:
        raise AppError("Invalid filename.", status_code=400, code="invalid_filename")
    root = _attachments_dir().resolve()
    candidate = (root / filename).resolve()
    if root not in candidate.parents or not candidate.is_file():
        raise AppError("Attachment not found.", status_code=404, code="attachment_not_found")
    return candidate


async def save_avatar(file: UploadFile) -> str:
    """Validate and persist an avatar image, returning its storage key."""
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_AVATAR_TYPES:
        raise AppError(
            "Unsupported image type. Allowed formats: PNG, JPEG, WebP.",
            status_code=400,
            code="invalid_avatar_type",
        )

    data = await file.read(settings.max_avatar_bytes + 1)
    if not data:
        raise AppError("Uploaded file is empty.", status_code=400, code="empty_file")
    if len(data) > settings.max_avatar_bytes:
        raise AppError(
            f"Avatar exceeds maximum allowed size ({settings.max_avatar_bytes // (1024 * 1024)} MB).",
            status_code=413,
            code="avatar_too_large",
        )
    if not _has_valid_magic_bytes(content_type, data):
        raise AppError(
            "File contents do not match the declared image format.",
            status_code=400,
            code="invalid_image_signature",
        )

    filename = f"{uuid.uuid4().hex}{ALLOWED_AVATAR_TYPES[content_type]}"
    key = f"avatars/{filename}"

    if settings.storage_backend == "local":
        target = _avatars_dir() / filename
        target.write_bytes(data)
        logger.info("Saved avatar object: %s (%d bytes)", key, len(data))
        return key

    raise AppError(
        "Configured object storage backend is not yet connected in this environment.",
        status_code=501,
        code="storage_backend_unavailable",
    )


def resolve_local_avatar_path(filename: str) -> Path:
    """Safely resolve a local avatar filename, preventing path traversal."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise AppError("Invalid filename.", status_code=400, code="invalid_filename")
    avatars_root = _avatars_dir().resolve()
    candidate = (avatars_root / filename).resolve()
    if avatars_root not in candidate.parents or not candidate.is_file():
        raise AppError("Avatar not found.", status_code=404, code="avatar_not_found")
    return candidate


def delete_avatar(key: str | None) -> None:
    """Remove an existing avatar object if present."""
    if not key:
        return
    if settings.storage_backend == "local" and key.startswith("avatars/"):
        filename = key.split("/", 1)[1]
        try:
            path = resolve_local_avatar_path(filename)
            path.unlink(missing_ok=True)
        except AppError:
            return


def build_avatar_url(key: str | None) -> str | None:
    if not key:
        return None
    if key.startswith("avatars/"):
        filename = key.split("/", 1)[1]
        return f"{settings.api_v1_prefix}/media/avatars/{filename}"
    return None
