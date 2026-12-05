"""Secure image upload handling using Pillow (decode, re-encode, strip EXIF, private storage)."""

from __future__ import annotations

import io
import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

from app.errors import AppError

Image.MAX_IMAGE_PIXELS = 16_000_000
_MAX_DIMENSION = 4096

_FORMAT_TO_EXT = {
    "JPEG": ("jpg", "JPEG"),
    "PNG": ("png", "PNG"),
    "WEBP": ("webp", "WEBP"),
}


def validate_and_save_photo(file_storage: FileStorage) -> str:
    """Validate, re-encode (stripping EXIF), and save an uploaded breakdown photo."""
    max_bytes = int(current_app.config.get("MAX_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024))
    raw_bytes = file_storage.stream.read(max_bytes + 1)
    if not raw_bytes:
        raise AppError("VALIDATION_ERROR", "Uploaded image is empty.", 422, {"photo": ["Empty file."]})
    if len(raw_bytes) > max_bytes:
        raise AppError(
            "FILE_TOO_LARGE",
            f"Image exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            422,
            {"photo": ["File size exceeds limit."]},
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in _FORMAT_TO_EXT:
                raise AppError(
                    "UNSUPPORTED_IMAGE_FORMAT",
                    "Only JPG, PNG, and WEBP images are allowed.",
                    422,
                    {"photo": ["Unsupported image format."]},
                )
            width, height = img.size
            if width <= 0 or height <= 0 or width > _MAX_DIMENSION or height > _MAX_DIMENSION:
                raise AppError(
                    "INVALID_IMAGE_DIMENSIONS",
                    f"Image dimensions must be within {_MAX_DIMENSION}x{_MAX_DIMENSION}.",
                    422,
                    {"photo": ["Image dimensions out of bounds."]},
                )

            ext, save_fmt = _FORMAT_TO_EXT[fmt]
            # Re-encode into a fresh image to strip all EXIF/metadata
            mode = "RGBA" if (fmt in {"PNG", "WEBP"} and img.mode in {"RGBA", "LA", "P"}) else "RGB"
            clean_img = img.convert(mode)
            out_buf = io.BytesIO()
            clean_img.save(out_buf, format=save_fmt)
            clean_bytes = out_buf.getvalue()
    except AppError:
        raise
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError) as exc:
        raise AppError(
            "INVALID_IMAGE",
            "Uploaded file is not a valid image.",
            422,
            {"photo": ["Invalid or corrupted image file."]},
        ) from exc

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    random_name = f"{uuid.uuid4().hex}.{ext}"
    target_path = (upload_dir / random_name).resolve()
    target_path.write_bytes(clean_bytes)
    return random_name


def resolve_photo_path(stored_filename: str) -> Path:
    """Safely resolve a stored photo filename inside UPLOAD_FOLDER."""
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    candidate = (upload_dir / stored_filename).resolve()
    if candidate.parent != upload_dir or not candidate.is_file():
        raise AppError("NOT_FOUND", "Photo not found.", 404)
    return candidate
