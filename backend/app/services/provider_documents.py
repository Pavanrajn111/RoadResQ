"""Private provider document upload and review operations."""

from __future__ import annotations

import io
import json
import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.errors import AppError
from app.extensions import db
from app.models.audit import AuditLog
from app.models.provider import ProviderDocument, ProviderProfile

_DOCUMENT_TYPES = {"ID", "SHOP_PHOTO", "LICENSE"}
_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


def save_provider_document(*, provider: ProviderProfile, document_type: str, upload: FileStorage) -> ProviderDocument:
    kind = (document_type or "").strip().upper()
    if kind not in _DOCUMENT_TYPES:
        raise AppError(
            "VALIDATION_ERROR",
            "Choose ID, shop photo, or licence.",
            422,
            {"document_type": ["Unsupported document type."]},
        )
    filename = secure_filename(upload.filename or "")
    suffix = Path(filename).suffix.lower()
    if not filename or suffix not in _IMAGE_SUFFIXES | {".pdf"}:
        raise AppError(
            "UNSUPPORTED_DOCUMENT",
            "Upload a PDF, JPG, PNG, or WEBP file.",
            422,
            {"document": ["Unsupported document format."]},
        )
    if kind == "SHOP_PHOTO" and suffix == ".pdf":
        raise AppError(
            "UNSUPPORTED_DOCUMENT",
            "A shop photo must be an image.",
            422,
            {"document": ["Shop photo must be an image."]},
        )
    maximum = int(current_app.config["MAX_PROVIDER_DOCUMENT_BYTES"])
    raw = upload.stream.read(maximum + 1)
    if not raw:
        raise AppError("VALIDATION_ERROR", "The uploaded document is empty.", 422)
    if len(raw) > maximum:
        raise AppError(
            "FILE_TOO_LARGE",
            f"Document exceeds {maximum // (1024 * 1024)} MB.",
            422,
            {"document": ["File size exceeds the document limit."]},
        )

    if suffix == ".pdf":
        if not raw.startswith(b"%PDF-"):
            raise AppError("INVALID_DOCUMENT", "The file is not a valid PDF.", 422)
        safe_bytes = raw
    else:
        try:
            with Image.open(io.BytesIO(raw)) as image:
                image.verify()
            with Image.open(io.BytesIO(raw)) as image:
                if image.width > 4096 or image.height > 4096:
                    raise AppError(
                        "INVALID_IMAGE_DIMENSIONS",
                        "Image dimensions must be within 4096x4096.",
                        422,
                    )
                mode = "RGBA" if image.mode in {"RGBA", "LA"} else "RGB"
                output = io.BytesIO()
                image.convert(mode).save(output, format="PNG" if suffix == ".png" else "JPEG")
                safe_bytes = output.getvalue()
        except AppError:
            raise
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError) as exc:
            raise AppError("INVALID_DOCUMENT", "The file is not a valid image.", 422) from exc

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_suffix = ".pdf" if suffix == ".pdf" else (".png" if suffix == ".png" else ".jpg")
    stored_name = f"provider-{uuid.uuid4().hex}{safe_suffix}"
    target = (upload_dir / stored_name).resolve()
    if target.parent != upload_dir:
        raise AppError("INVALID_DOCUMENT", "Document storage path is invalid.", 500)
    target.write_bytes(safe_bytes)

    document = (
        db.session.query(ProviderDocument)
        .filter(
            ProviderDocument.provider_id == provider.id,
            ProviderDocument.document_type == kind,
        )
        .first()
    )
    if document is None:
        document = ProviderDocument(
            provider_id=provider.id,
            document_type=kind,
            stored_filename=stored_name,
            original_filename=filename[:255],
            status="PENDING",
        )
        db.session.add(document)
    else:
        old_path = (upload_dir / document.stored_filename).resolve()
        document.stored_filename = stored_name
        document.original_filename = filename[:255]
        document.status = "PENDING"
        document.review_note = None
        if old_path.parent == upload_dir and old_path.is_file():
            old_path.unlink()
    db.session.commit()
    return document


def decide_provider_document(
    *, admin_user_id: int, document_id: int, decision: str, note: str | None = None
) -> ProviderDocument:
    clean_decision = (decision or "").strip().upper()
    if clean_decision not in {"APPROVE", "REJECT"}:
        raise AppError("VALIDATION_ERROR", "Decision must be APPROVE or REJECT.", 422)
    document = db.session.get(ProviderDocument, document_id)
    if document is None:
        raise AppError("NOT_FOUND", "Provider document not found.", 404)
    document.status = "APPROVED" if clean_decision == "APPROVE" else "REJECTED"
    document.review_note = (note or "").strip()[:255] or None
    db.session.add(
        AuditLog(
            actor_user_id=admin_user_id,
            action=f"PROVIDER_DOCUMENT_{document.status}",
            entity_type="ProviderDocument",
            entity_id=document.id,
            metadata_json=json.dumps(
                {"provider_id": document.provider_id, "note": document.review_note}
            ),
        )
    )
    db.session.commit()
    return document
