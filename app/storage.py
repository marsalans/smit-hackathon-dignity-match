"""Private GCS uploader / auth-gated reader (zero public URLs) with local vault fallback."""

from __future__ import annotations

import hashlib
import logging
import mimetypes
import re
import threading
import uuid
from pathlib import Path
from typing import Any

from app.config import GCP_PROJECT, GCS_BUCKET, LOCAL_VAULT_DIR

logger = logging.getLogger("dignitymatch.storage")

_lock = threading.RLock()
_gcs_bucket = None
_gcs_checked = False
_use_local = False


def _sanitize_name(filename: str) -> str:
    base = Path(filename or "evidence.bin").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:80] or "evidence.bin"


def _init_gcs() -> None:
    global _gcs_bucket, _gcs_checked, _use_local
    if _gcs_checked:
        return
    with _lock:
        if _gcs_checked:
            return
        _gcs_checked = True
        from app.db import has_adc_credentials
        if not has_adc_credentials():
            _gcs_bucket = None
            _use_local = True
            LOCAL_VAULT_DIR.mkdir(parents=True, exist_ok=True)
            logger.info("No local GCP ADC detected. Using isolated local vault at %s", LOCAL_VAULT_DIR)
            return
        try:
            from google.cloud import storage
            client = storage.Client(project=GCP_PROJECT) if GCP_PROJECT else storage.Client()
            bucket = client.bucket(GCS_BUCKET)
            if not bucket.exists():
                raise RuntimeError(f"Bucket {GCS_BUCKET} not accessible")
            _gcs_bucket = bucket
            _use_local = False
            logger.info("Connected to private GCS vault bucket=%s", GCS_BUCKET)
        except Exception as exc:
            _gcs_bucket = None
            _use_local = True
            LOCAL_VAULT_DIR.mkdir(parents=True, exist_ok=True)
            logger.warning(
                "GCS unavailable (%s). Using isolated local vault at %s",
                exc.__class__.__name__,
                LOCAL_VAULT_DIR,
            )


def backend_name() -> str:
    _init_gcs()
    return "local_vault" if _use_local else f"gcs:{GCS_BUCKET}"


def upload_private_evidence(
    case_id: str,
    data: bytes,
    filename: str,
    content_type: str | None = None,
) -> dict[str, Any]:
    """Store sensitive evidence privately. NEVER generates a public URL."""
    _init_gcs()
    safe_name = _sanitize_name(filename)
    ct = content_type or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
    digest = hashlib.sha256(data).hexdigest()
    object_key = f"vault/{case_id}/{uuid.uuid4().hex[:8]}_{safe_name}"

    if not _use_local and _gcs_bucket is not None:
        blob = _gcs_bucket.blob(object_key)
        blob.cache_control = "private, no-store, max-age=0"
        blob.upload_from_string(data, content_type=ct)
        backend = f"gcs:{GCS_BUCKET}"
    else:
        dest = LOCAL_VAULT_DIR / object_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        backend = "local_vault"

    return {
        "object_key": object_key,
        "filename": safe_name,
        "content_type": ct,
        "size_bytes": len(data),
        "sha256": digest,
        "backend": backend,
        "public_url": None,
    }


def read_private_evidence(object_key: str) -> tuple[bytes, str] | None:
    """Auth-gated reader invoked only after RBAC + audit log check."""
    _init_gcs()
    if ".." in object_key or not object_key.startswith("vault/"):
        return None

    if not _use_local and _gcs_bucket is not None:
        blob = _gcs_bucket.blob(object_key)
        if not blob.exists():
            return None
        return blob.download_as_bytes(), blob.content_type or "application/octet-stream"

    src = LOCAL_VAULT_DIR / object_key
    if not src.exists():
        return None
    ct = mimetypes.guess_type(src.name)[0] or "application/octet-stream"
    return src.read_bytes(), ct
