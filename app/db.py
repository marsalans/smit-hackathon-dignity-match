"""Firestore Native client with automatic local JSON fallback when ADC is unavailable."""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import GCP_PROJECT, LOCAL_DATA_DIR

logger = logging.getLogger("dignitymatch.db")

_lock = threading.RLock()
_firestore_client = None
_firestore_checked = False
_use_local = False


def has_adc_credentials() -> bool:
    """Fast local check so startup doesn't hang waiting on the GCE metadata server."""
    if os.getenv("K_SERVICE") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return True
    appdata = os.getenv("APPDATA", "")
    candidates = [
        Path.home() / ".config" / "gcloud" / "application_default_credentials.json",
    ]
    if appdata:
        candidates.append(Path(appdata) / "gcloud" / "application_default_credentials.json")
    return any(p.exists() for p in candidates)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _init_firestore() -> None:
    global _firestore_client, _firestore_checked, _use_local
    if _firestore_checked:
        return
    with _lock:
        if _firestore_checked:
            return
        _firestore_checked = True
        if not has_adc_credentials():
            _firestore_client = None
            _use_local = True
            LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
            logger.info("No local GCP ADC detected. Using local JSON fallback at %s", LOCAL_DATA_DIR)
            return
        try:
            from google.cloud import firestore
            kwargs: dict[str, Any] = {}
            if GCP_PROJECT:
                kwargs["project"] = GCP_PROJECT
            client = firestore.Client(**kwargs)
            list(client.collection("organizations").limit(1).stream())
            _firestore_client = client
            _use_local = False
            logger.info("Connected to Google Cloud Firestore (project=%s)", GCP_PROJECT or "default")
        except Exception as exc:
            _firestore_client = None
            _use_local = True
            LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
            logger.warning(
                "Firestore ADC unavailable (%s). Using local JSON fallback at %s",
                exc.__class__.__name__,
                LOCAL_DATA_DIR,
            )


def backend_name() -> str:
    _init_firestore()
    return "local_json" if _use_local else "firestore"


def is_firestore_live() -> bool:
    _init_firestore()
    return not _use_local


def _collection_path(collection: str) -> Path:
    LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return LOCAL_DATA_DIR / f"{collection}.json"


def _read_local(collection: str) -> dict[str, dict[str, Any]]:
    path = _collection_path(collection)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_local(collection: str, data: dict[str, dict[str, Any]]) -> None:
    path = _collection_path(collection)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def get_doc(collection: str, doc_id: str) -> dict[str, Any] | None:
    _init_firestore()
    if not _use_local and _firestore_client is not None:
        snap = _firestore_client.collection(collection).document(doc_id).get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        data.setdefault("id", snap.id)
        return data
    with _lock:
        store = _read_local(collection)
        doc = store.get(doc_id)
        if doc is None:
            return None
        result = dict(doc)
        result.setdefault("id", doc_id)
        return result


def set_doc(collection: str, doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
    _init_firestore()
    payload = dict(data)
    payload["id"] = doc_id
    if not _use_local and _firestore_client is not None:
        _firestore_client.collection(collection).document(doc_id).set(payload)
        return payload
    with _lock:
        store = _read_local(collection)
        store[doc_id] = payload
        _write_local(collection, store)
    return payload


def update_doc(collection: str, doc_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    _init_firestore()
    if not _use_local and _firestore_client is not None:
        ref = _firestore_client.collection(collection).document(doc_id)
        snap = ref.get()
        if not snap.exists:
            return None
        ref.update(updates)
        updated = ref.get().to_dict() or {}
        updated.setdefault("id", doc_id)
        return updated
    with _lock:
        store = _read_local(collection)
        if doc_id not in store:
            return None
        store[doc_id].update(updates)
        store[doc_id]["id"] = doc_id
        _write_local(collection, store)
        return dict(store[doc_id])


def add_doc(collection: str, data: dict[str, Any]) -> dict[str, Any]:
    doc_id = data.get("id") or uuid.uuid4().hex[:12]
    return set_doc(collection, doc_id, data)


def list_docs(collection: str, limit: int | None = None) -> list[dict[str, Any]]:
    _init_firestore()
    if not _use_local and _firestore_client is not None:
        query = _firestore_client.collection(collection)
        if limit:
            query = query.limit(limit)
        results = []
        for snap in query.stream():
            d = snap.to_dict() or {}
            d.setdefault("id", snap.id)
            results.append(d)
        return results
    with _lock:
        store = _read_local(collection)
        items = [dict(v, id=k) for k, v in store.items()]
        return items[:limit] if limit else items


def find_one(collection: str, field: str, value: Any) -> dict[str, Any] | None:
    for doc in list_docs(collection):
        if doc.get(field) == value:
            return doc
    return None


def log_audit(
    action: str,
    actor_email: str,
    actor_role: str = "PUBLIC",
    case_id: str | None = None,
    details: str = "",
) -> dict[str, Any]:
    entry = {
        "id": f"aud-{uuid.uuid4().hex[:10]}",
        "timestamp": utc_now_iso(),
        "action": action,
        "actor_email": actor_email,
        "actor_role": actor_role,
        "case_id": case_id or "",
        "details": details,
        "public_vault_exposure": 0,
    }
    return set_doc("audit_logs", entry["id"], entry)
