"""DignityMatch Karachi — Single-service FastAPI application."""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app import db, storage
from app.ai_engine import extract_profile, extract_profile_from_audio, extract_profile_with_telemetry
from app.auth import (
    authenticate_user,
    clear_session_cookie,
    create_session_token,
    get_optional_user,
    hash_password,
    public_user_view,
    require_roles,
    require_user,
    set_session_cookie,
)
from app.matcher import rank_cases
from app.seed import seed_all

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("dignitymatch.main")

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_all()
    logger.info(
        "DignityMatch Karachi ready | db=%s | storage=%s",
        db.backend_name(),
        storage.backend_name(),
    )
    yield


app = FastAPI(
    title="DignityMatch Karachi",
    description="Calm, zero-graphic-imagery missing & unidentified person registry for Karachi.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: str
    password: str


class EnrollRequest(BaseModel):
    organization_name: str
    agency_type: str = "welfare"
    branch: str = ""
    operator_name: str
    email: str
    badge_id: str
    password: str


class ApprovalDecisionRequest(BaseModel):
    decision: str  # "APPROVE" | "REJECT"
    role: str | None = None


class ForensicUpdateRequest(BaseModel):
    nadra_biometric_status: str | None = None
    sfdl_dna_status: str | None = None
    sfdl_sample_code: str | None = None


class VerifyTicketRequest(BaseModel):
    case_id: str
    family_name: str
    phone: str
    relationship: str = "Family Member"
    confirming_detail: str


class TicketStatusRequest(BaseModel):
    status: str  # "Pending" | "Desk Contacted" | "Reunited"


class SearchBody(BaseModel):
    query: str = ""


class PreviewBody(BaseModel):
    notes: str = ""
    use_ai: bool = False


def _next_case_id() -> str:
    cases = db.list_docs("cases")
    nums: list[int] = []
    for c in cases:
        m = re.search(r"(\d+)$", c.get("case_id", "") or c.get("id", ""))
        if m:
            nums.append(int(m.group(1)))
    nxt = (max(nums) + 1) if nums else 1045
    return f"DM-KHI-{nxt}"


def _role_for_agency(agency_type: str) -> str:
    mapping = {
        "cplc": "SUPER_ADMIN",
        "welfare": "INTAKE_DESK",
        "hospital": "HOSPITAL_ER",
        "sfdl": "FORENSIC_LAB",
        "nadra": "BIOMETRIC_VERIFIER",
    }
    return mapping.get((agency_type or "welfare").lower(), "INTAKE_DESK")


# ---------------------------------------------------------------------------
# Favicon (prevents 404 noise in Cloud Run logs)
# ---------------------------------------------------------------------------

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    '<rect width="32" height="32" rx="7" fill="#0F2942"/>'
    '<path d="M16 6l8 3.2v6.1c0 5-3.4 9.5-8 10.7-4.6-1.2-8-5.7-8-10.7V9.2L16 6z" '
    'fill="#0D9488" stroke="#FFFFFF" stroke-width="1.5" stroke-linejoin="round"/>'
    '<path d="M16 12.2c-1.1-1.3-3.2-1.2-4.1.2-.8 1.2-.4 2.9 4.1 5.6 4.5-2.7 4.9-4.4 4.1-5.6-.9-1.4-3-1.5-4.1-.2z" '
    'fill="#FFFFFF"/>'
    '</svg>'
)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(content=FAVICON_SVG, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


# ---------------------------------------------------------------------------
# HTML Page Routes (6 Stitch-ported Jinja2 Templates)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def page_search(request: Request, q: str = Query(default="")):
    t0 = time.perf_counter()
    user = get_optional_user(request)
    all_cases = db.list_docs("cases")
    all_cases.sort(key=lambda c: c.get("logged_at", ""), reverse=True)
    ranked = rank_cases(all_cases, q)
    # Show top 6 by default on initial portal load (or all matching on query)
    display_cases = ranked if q else ranked[:6]
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return templates.TemplateResponse(
        request=request,
        name="search.html",
        context={
            "user": public_user_view(user) if user else None,
            "cases": display_cases,
            "all_cases": all_cases,
            "total_cases": len(all_cases),
            "query": q,
            "ai_engine_used": "Hybrid Matcher (Local)",
            "ai_latency_ms": latency_ms,
        },
    )


@app.get("/case/{case_id}", response_class=HTMLResponse)
def page_dossier(request: Request, case_id: str):
    user = get_optional_user(request)
    case = db.get_doc("cases", case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case {case_id} not found")
    # Ensure non-graphic public invariant
    safe_case = dict(case)
    safe_case.pop("vault_object_key", None)
    safe_case.setdefault("confidence_band", safe_case.get("default_confidence_band", "High"))
    safe_case.setdefault("match_score", safe_case.get("default_score", 89))
    db.log_audit(
        action="PUBLIC_RENDER",
        actor_email=user["email"] if user else "public",
        actor_role=user["role"] if user else "PUBLIC",
        case_id=case_id,
        details="mode=SVG_SILHOUETTE_ONLY graphic_assets=0",
    )
    return templates.TemplateResponse(
        request=request,
        name="dossier.html",
        context={
            "user": public_user_view(user) if user else None,
            "case": safe_case,
        },
    )


@app.get("/login", response_class=HTMLResponse)
def page_login(request: Request):
    user = get_optional_user(request)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"user": public_user_view(user) if user else None},
    )


@app.get("/enroll", response_class=HTMLResponse)
def page_enroll(request: Request):
    user = get_optional_user(request)
    return templates.TemplateResponse(
        request=request,
        name="enroll.html",
        context={"user": public_user_view(user) if user else None},
    )


@app.get("/desk/intake", response_class=HTMLResponse)
def page_intake(request: Request):
    user = get_optional_user(request)
    if not user:
        return RedirectResponse(url="/login?next=/desk/intake", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="intake.html",
        context={
            "user": public_user_view(user),
            "draft_case_id": _next_case_id(),
        },
    )


@app.get("/desk/queue", response_class=HTMLResponse)
def page_queue(request: Request):
    user = get_optional_user(request)
    if not user:
        return RedirectResponse(url="/login?next=/desk/queue", status_code=302)
    tickets = sorted(db.list_docs("verification_tickets"), key=lambda x: x.get("created_at", ""), reverse=True)
    cases = sorted(db.list_docs("cases"), key=lambda x: x.get("case_id", ""), reverse=True)
    pending_users = [
        public_user_view(u)
        for u in db.list_docs("staff_users")
        if u.get("status") == "PENDING_APPROVAL"
    ]
    audit_logs = sorted(db.list_docs("audit_logs"), key=lambda x: x.get("timestamp", ""), reverse=True)[:40]
    return templates.TemplateResponse(
        request=request,
        name="queue.html",
        context={
            "user": public_user_view(user),
            "tickets": tickets,
            "cases": cases,
            "pending_users": pending_users,
            "audit_logs": audit_logs,
            "db_backend": db.backend_name(),
            "storage_backend": storage.backend_name(),
        },
    )


# ---------------------------------------------------------------------------
# Health & Public Search APIs
# ---------------------------------------------------------------------------

@app.get("/api/health")
def api_health():
    return {
        "status": "ok",
        "service": "DignityMatch Karachi",
        "db_backend": db.backend_name(),
        "storage_backend": storage.backend_name(),
        "public_vault_exposures": 0,
        "cases_count": len(db.list_docs("cases")),
    }


@app.get("/api/cases")
def api_list_cases():
    cases = []
    for c in db.list_docs("cases"):
        item = dict(c)
        item.pop("vault_object_key", None)
        cases.append(item)
    cases.sort(key=lambda x: x.get("logged_at", ""), reverse=True)
    return {"cases": cases, "total": len(cases)}


@app.get("/api/cases/{case_id}")
def api_get_case(case_id: str):
    case = db.get_doc("cases", case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    safe = dict(case)
    safe["has_private_vault_file"] = bool(safe.pop("vault_object_key", None))
    return safe


@app.get("/api/search")
def api_search_get(q: str = Query(default="")):
    t0 = time.perf_counter()
    all_cases = db.list_docs("cases")
    all_cases.sort(key=lambda c: c.get("logged_at", ""), reverse=True)
    ranked = rank_cases(all_cases, q)
    sanitized = []
    for item in ranked:
        clean = dict(item)
        clean.pop("vault_object_key", None)
        sanitized.append(clean)
    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return {
        "query": q,
        "total_registry": len(all_cases),
        "results": sanitized,
        "never_confirmed_match": True,
        "ai_engine_used": "Hybrid Matcher (Multilingual)",
        "ai_latency_ms": latency_ms,
        "public_vault_leaks": 0,
    }


@app.post("/api/search")
def api_search_post(body: SearchBody):
    return api_search_get(q=body.query)


@app.post("/api/verify-request", status_code=status.HTTP_201_CREATED)
def api_verify_request(body: VerifyTicketRequest):
    if not db.get_doc("cases", body.case_id):
        raise HTTPException(status_code=404, detail=f"Case {body.case_id} not found")
    ticket_id = f"VER-{uuid.uuid4().hex[:4].upper()}"
    ticket = {
        "id": ticket_id,
        "case_id": body.case_id,
        "family_name": body.family_name.strip(),
        "phone": body.phone.strip(),
        "relationship": body.relationship.strip(),
        "confirming_detail": body.confirming_detail.strip(),
        "status": "Pending",
        "created_at": db.utc_now_iso(),
    }
    db.set_doc("verification_tickets", ticket_id, ticket)
    db.log_audit(
        action="VERIFY_TICKET_CREATED",
        actor_email="family_portal",
        actor_role="PUBLIC",
        case_id=body.case_id,
        details=f"ticket_id={ticket_id}",
    )
    return {"ticket": ticket, "message": f"Ticket #{ticket_id} logged."}


# ---------------------------------------------------------------------------
# Auth & Institutional Enrollment APIs
# ---------------------------------------------------------------------------

@app.post("/api/auth/login")
def api_login(body: LoginRequest, response: Response):
    user = authenticate_user(body.email, body.password)
    token = create_session_token(user)
    set_session_cookie(response, token)
    db.log_audit(
        action="AUTH_LOGIN",
        actor_email=user["email"],
        actor_role=user["role"],
        details="status=OK",
    )
    return {"user": public_user_view(user)}


@app.post("/api/auth/logout")
def api_logout(response: Response):
    clear_session_cookie(response)
    return {"ok": True}


@app.get("/api/auth/me")
def api_me(user: dict[str, Any] = Depends(require_user)):
    return {"user": public_user_view(user)}


@app.post("/api/enroll", status_code=status.HTTP_201_CREATED)
def api_enroll(body: EnrollRequest):
    email = body.email.strip().lower()
    if db.find_one("staff_users", "email", email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if len(body.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")

    now = db.utc_now_iso()
    org_id = f"org-{uuid.uuid4().hex[:8]}"
    org = {
        "id": org_id,
        "name": body.organization_name.strip(),
        "agency_type": body.agency_type.strip().lower(),
        "branch": body.branch.strip() or "Karachi",
        "status": "PENDING_APPROVAL",
        "created_at": now,
    }
    db.set_doc("organizations", org_id, org)

    user_id = f"usr-{uuid.uuid4().hex[:8]}"
    assigned_role = _role_for_agency(body.agency_type)
    # Never auto-grant SUPER_ADMIN via self-enrollment
    if assigned_role == "SUPER_ADMIN":
        assigned_role = "INTAKE_DESK"

    new_user = {
        "id": user_id,
        "email": email,
        "password_hash": hash_password(body.password),
        "name": body.operator_name.strip(),
        "role": assigned_role,
        "status": "PENDING_APPROVAL",
        "org_id": org_id,
        "org_name": org["name"],
        "badge_id": body.badge_id.strip(),
        "created_at": now,
    }
    db.set_doc("staff_users", user_id, new_user)

    db.log_audit(
        action="ORG_ENROLL_SUBMITTED",
        actor_email=email,
        actor_role="PENDING",
        details=f"org={org['name']} status=PENDING_APPROVAL badge={new_user['badge_id']}",
    )
    return {
        "user": public_user_view(new_user),
        "organization": org,
        "message": "Enrollment submitted. Account status is PENDING_APPROVAL awaiting CPLC Admin review.",
    }


@app.get("/api/admin/approvals")
def api_list_approvals(user: dict[str, Any] = Depends(require_roles(["SUPER_ADMIN"]))):
    pending = [
        public_user_view(u)
        for u in db.list_docs("staff_users")
        if u.get("status") == "PENDING_APPROVAL"
    ]
    return {"pending_users": pending}


@app.post("/api/admin/approvals/{user_id}")
def api_decide_approval(
    user_id: str,
    body: ApprovalDecisionRequest,
    admin: dict[str, Any] = Depends(require_roles(["SUPER_ADMIN"])),
):
    target = db.get_doc("staff_users", user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Operator account not found.")

    decision = body.decision.strip().upper()
    if decision not in {"APPROVE", "APPROVED", "ACTIVE", "REJECT", "REJECTED"}:
        raise HTTPException(status_code=400, detail="Decision must be APPROVE or REJECT.")

    new_status = "ACTIVE" if decision in {"APPROVE", "APPROVED", "ACTIVE"} else "REJECTED"
    updates: dict[str, Any] = {"status": new_status, "reviewed_by": admin["email"], "reviewed_at": db.utc_now_iso()}
    if body.role and body.role in {"INTAKE_DESK", "HOSPITAL_ER", "FORENSIC_LAB", "BIOMETRIC_VERIFIER", "SUPER_ADMIN"}:
        updates["role"] = body.role

    updated = db.update_doc("staff_users", user_id, updates)
    if target.get("org_id"):
        db.update_doc("organizations", target["org_id"], {"status": new_status})

    db.log_audit(
        action="ORG_APPROVAL" if new_status == "ACTIVE" else "ORG_REJECTED",
        actor_email=admin["email"],
        actor_role=admin["role"],
        details=f"operator={target['email']} org={target.get('org_name', '')} status={new_status}",
    )
    return {"user": public_user_view(updated or target), "status": new_status}


# ---------------------------------------------------------------------------
# Staff Intake, AI Extraction & Zero-Leak Vault APIs
# ---------------------------------------------------------------------------

@app.post("/api/extract-preview")
def api_extract_preview(
    body: PreviewBody,
    _user: dict[str, Any] = Depends(require_roles(["INTAKE_DESK", "HOSPITAL_ER", "SUPER_ADMIN"])),
):
    profile, tel = extract_profile_with_telemetry(body.notes, allow_remote=body.use_ai)
    return {
        "profile": profile.model_dump(),
        "engine": tel["ai_engine"],
        "ai_engine_used": tel["ai_engine_used"],
        "ai_latency_ms": tel["ai_latency_ms"],
        "public_vault_leaks": 0,
    }


@app.post("/api/intake/audio")
async def api_intake_audio(
    audio: UploadFile = File(...),
    notes: str = Form(default=""),
    user: dict[str, Any] = Depends(require_roles(["INTAKE_DESK", "HOSPITAL_ER", "SUPER_ADMIN"])),
):
    raw = await audio.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file exceeds 15 MB limit.")

    mime = (audio.content_type or "audio/webm").split(";", 1)[0].strip().lower()
    if mime in {"application/octet-stream", ""}:
        ext = Path(audio.filename or "").suffix.lower()
        mime = {
            ".wav": "audio/wav",
            ".mp3": "audio/mp3",
            ".m4a": "audio/mp4",
            ".ogg": "audio/ogg",
            ".webm": "audio/webm",
        }.get(ext, "audio/webm")

    profile, tel = extract_profile_from_audio(raw, audio_mime=mime, context_notes=notes)
    db.log_audit(
        action="AUDIO_INTAKE_EXTRACT",
        actor_email=user["email"],
        actor_role=user["role"],
        details=f"mime={mime} bytes={len(raw)} engine={tel['ai_engine']} latency_ms={tel['ai_latency_ms']}",
    )
    return {
        "profile": profile.model_dump(),
        "transcript": profile.transcript,
        "ai_engine": tel["ai_engine"],
        "ai_engine_used": tel["ai_engine_used"],
        "ai_latency_ms": tel["ai_latency_ms"],
        "public_vault_leaks": 0,
    }


@app.post("/api/intake", status_code=status.HTTP_201_CREATED)
async def api_intake(
    notes: str = Form(...),
    category: str = Form(default="Lost / Shelter"),
    karachi_area: str = Form(default=""),
    facility_name: str = Form(default=""),
    safe_item_image: UploadFile | None = File(default=None),
    vault_file: UploadFile | None = File(default=None),
    user: dict[str, Any] = Depends(require_roles(["INTAKE_DESK", "HOSPITAL_ER", "SUPER_ADMIN"])),
):
    # Safe garment/item image ONLY may be sent to Gemini (never vault_file!)
    img_bytes: bytes | None = None
    img_mime: str | None = None
    if safe_item_image and safe_item_image.filename:
        raw = await safe_item_image.read()
        if raw and len(raw) <= 5 * 1024 * 1024:
            img_bytes = raw
            img_mime = safe_item_image.content_type or "image/jpeg"

    profile, tel = extract_profile_with_telemetry(notes, image_bytes=img_bytes, image_mime=img_mime, allow_remote=True)
    engine = tel["ai_engine"]
    case_id = _next_case_id()
    now = db.utc_now_iso()

    # Private Evidence Vault (strictly isolated, ZERO public URLs, NEVER sent to Gemini)
    vault_meta: dict[str, Any] | None = None
    if vault_file and vault_file.filename:
        v_bytes = await vault_file.read()
        if v_bytes:
            vault_meta = storage.upload_private_evidence(
                case_id=case_id,
                data=v_bytes,
                filename=vault_file.filename,
                content_type=vault_file.content_type,
            )
            db.log_audit(
                action="VAULT_UPLOAD",
                actor_email=user["email"],
                actor_role=user["role"],
                case_id=case_id,
                details=f"backend={vault_meta['backend']} size={vault_meta['size_bytes']} public_url=NONE",
            )

    org = db.get_doc("organizations", user.get("org_id", "")) or {}
    fac = facility_name.strip() or user.get("org_name") or "Karachi Partner Desk"
    zone = karachi_area.strip() or profile.karachi_zone

    record: dict[str, Any] = {
        "id": case_id,
        "case_id": case_id,
        "category": category.strip() or "Lost / Shelter",
        **profile.model_dump(),
        "karachi_zone": zone,
        "area_detail": zone,
        "facility_name": fac,
        "facility_short": fac.split("—")[0].strip()[:24],
        "facility_address": org.get("branch", "Karachi"),
        "facility_phone": org.get("phone", "1102"),
        "language_note": "Logged via Staff Intake Desk",
        "nadra_biometric_status": "Pending Match",
        "sfdl_dna_status": "Pending" if category != "Lost / Shelter" else "Not Required (Living)",
        "sfdl_sample_code": "",
        "logged_at": now.replace("T", " ").replace("Z", " UTC"),
        "created_at": now,
        "created_by": user["email"],
        "ai_engine": engine,
        "ai_engine_used": tel["ai_engine_used"],
        "ai_latency_ms": tel["ai_latency_ms"],
        "public_imagery": "DISABLED_SVG_ONLY",
        "vault_object_key": vault_meta["object_key"] if vault_meta else None,
    }
    db.set_doc("cases", case_id, record)

    db.log_audit(
        action="CASE_PUBLISHED",
        actor_email=user["email"],
        actor_role=user["role"],
        case_id=case_id,
        details=f"category={category} engine={engine} latency_ms={tel['ai_latency_ms']} public_imagery=DISABLED_SVG_ONLY",
    )

    public_case = dict(record)
    public_case.pop("vault_object_key", None)
    return {
        "case": public_case,
        "ai_engine": engine,
        "ai_engine_used": tel["ai_engine_used"],
        "ai_latency_ms": tel["ai_latency_ms"],
        "public_vault_leaks": 0,
        "vault_stored": bool(vault_meta),
        "vault_public_url": None,
    }


@app.get("/api/vault/{case_id}/download")
def api_vault_download(
    case_id: str,
    user: dict[str, Any] = Depends(require_roles(["SUPER_ADMIN", "HOSPITAL_ER", "FORENSIC_LAB", "BIOMETRIC_VERIFIER"])),
):
    case = db.get_doc("cases", case_id)
    if not case or not case.get("vault_object_key"):
        raise HTTPException(status_code=404, detail="No private vault file linked to this case.")
    res = storage.read_private_evidence(case["vault_object_key"])
    if not res:
        raise HTTPException(status_code=404, detail="Vault object not found.")
    data, content_type = res
    db.log_audit(
        action="VAULT_ACCESS",
        actor_email=user["email"],
        actor_role=user["role"],
        case_id=case_id,
        details="auth_gated_download=OK public_url=NONE",
    )
    return Response(content=data, media_type=content_type, headers={"Cache-Control": "private, no-store"})


# ---------------------------------------------------------------------------
# Forensic, Tickets & Audit APIs
# ---------------------------------------------------------------------------

@app.patch("/api/cases/{case_id}/forensics")
def api_update_forensics(
    case_id: str,
    body: ForensicUpdateRequest,
    user: dict[str, Any] = Depends(require_roles(["FORENSIC_LAB", "BIOMETRIC_VERIFIER", "SUPER_ADMIN"])),
):
    if not db.get_doc("cases", case_id):
        raise HTTPException(status_code=404, detail="Case not found.")
    updates: dict[str, Any] = {}
    if body.nadra_biometric_status is not None:
        updates["nadra_biometric_status"] = body.nadra_biometric_status.strip()
    if body.sfdl_dna_status is not None:
        updates["sfdl_dna_status"] = body.sfdl_dna_status.strip()
    if body.sfdl_sample_code is not None:
        updates["sfdl_sample_code"] = body.sfdl_sample_code.strip()
    updated = db.update_doc("cases", case_id, updates)
    db.log_audit(
        action="SFDL_SAMPLE_LINK",
        actor_email=user["email"],
        actor_role=user["role"],
        case_id=case_id,
        details=f"nadra={updates.get('nadra_biometric_status', '-')} sample={updates.get('sfdl_sample_code', '-')}",
    )
    if updated:
        updated.pop("vault_object_key", None)
    return {"case": updated}


@app.get("/api/tickets")
def api_list_tickets(_user: dict[str, Any] = Depends(require_user)):
    tickets = sorted(db.list_docs("verification_tickets"), key=lambda x: x.get("created_at", ""), reverse=True)
    return {"tickets": tickets}


@app.patch("/api/tickets/{ticket_id}")
def api_update_ticket(
    ticket_id: str,
    body: TicketStatusRequest,
    user: dict[str, Any] = Depends(require_user),
):
    if body.status not in {"Pending", "Desk Contacted", "Reunited"}:
        raise HTTPException(status_code=400, detail="Invalid ticket status.")
    updated = db.update_doc("verification_tickets", ticket_id, {"status": body.status, "updated_by": user["email"]})
    if not updated:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    db.log_audit(
        action="TICKET_STATUS_UPDATE",
        actor_email=user["email"],
        actor_role=user["role"],
        case_id=updated.get("case_id", ""),
        details=f"ticket_id={ticket_id} status={body.status}",
    )
    return {"ticket": updated}


@app.get("/api/audit-logs")
def api_audit_logs(_user: dict[str, Any] = Depends(require_user)):
    logs = sorted(db.list_docs("audit_logs"), key=lambda x: x.get("timestamp", ""), reverse=True)[:100]
    return {"logs": logs, "public_vault_exposures": 0}
