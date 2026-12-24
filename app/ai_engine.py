"""AI extraction engine with AQ. key auto-mode detection, low-latency thinking=0,
native multimodal Urdu/English audio intake, and 3-tier failover.

Tier 0 (Primary): Gemini via google-genai SDK (gemini-helium -> gemini-3.8-flash)
  - Sets thinking_budget=0 for <5s structured JSON extraction.
  - Auto-handles AQ. keys: tries standard Client(api_key=...) then vertexai=True, caching the working mode.
  - Skips retrying vertexai=True on transient 503/capacity errors to avoid burning latency.
Tier 1 (Failover): Groq OpenAI-compatible API (openai/gpt-oss-20b, JSON mode).
Tier 2 (Failover): Deterministic Python Urdu / Roman Urdu / English parser (never HTTP 500).
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

from app.config import (
    GEMINI_API_KEY,
    GEMINI_FALLBACK_MODEL,
    GEMINI_PRIMARY_MODEL,
    GROQ_API_KEY,
    GROQ_BASE_URL,
    GROQ_MODEL,
)

logger = logging.getLogger("dignitymatch.ai")


class BodyMarker(BaseModel):
    zone: str = Field(
        description="Anatomical zone key e.g. left_forearm, right_forearm, left_wrist, right_wrist, "
        "head, face, neck, chest, back, abdomen, left_hand, right_hand, left_leg, right_leg, foot"
    )
    type: str = Field(description="Marker type: scar, birthmark, tattoo, burn, mole, bandage, watch, ring, spectacle")
    note: str = Field(description="Short non-graphic clinical description")


class ExtractedProfile(BaseModel):
    gender: Literal["male", "female", "unknown"] = "unknown"
    age_min: int = Field(default=30, ge=1, le=105)
    age_max: int = Field(default=45, ge=1, le=105)
    build: Literal["slim", "medium", "broad", "heavy"] = "medium"
    hair_style: str = "short"
    facial_hair: str = "none"
    eyewear: bool = False
    top_garment: str = "shalwar kameez"
    top_color_name: str = "navy"
    top_color_hex: str = "#1E3A5F"
    bottom_garment: str = "shalwar"
    bottom_color_name: str = "charcoal"
    bottom_color_hex: str = "#334155"
    pattern: Literal["solid", "striped", "checkered", "floral", "plain"] = "solid"
    body_markers: list[BodyMarker] = Field(default_factory=list)
    items_found: list[str] = Field(default_factory=list)
    karachi_zone: str = "Karachi"
    summary_en: str = ""
    summary_ur: str = ""


class AudioExtractedProfile(ExtractedProfile):
    transcript: str = Field(
        default="",
        description="Verbatim transcript of the spoken Urdu, Roman Urdu, or English voice note.",
    )


_gemini_mode_lock = threading.Lock()
_cached_vertex_mode: bool | None = None  # None=untested, False=standard, True=vertexai=True
_vertex_disabled = False

SYSTEM_PROMPT = (
    "You are a clinical, compassionate humanitarian intake assistant for DignityMatch Karachi. "
    "Extract ONLY non-graphic structured attributes from the provided Urdu, Roman Urdu, or English notes "
    "(and optional non-graphic clothing/personal-item photo). "
    "Do not invent identities, names, or graphic injury details. "
    "Use realistic hex colors matching Karachi clothing (e.g. Navy #1E3A5F, White #F8FAFC, Beige #D6C7B2, "
    "Olive #4D5D3C, Maroon #7F1D1D, Charcoal #334155, Sky #38BDF8, Mustard #CA8A04, Black #1E293B, Grey #64748B). "
    "Provide a calm 1-sentence summary_en and a respectful Urdu script summary_ur."
)

AUDIO_SYSTEM_PROMPT = (
    SYSTEM_PROMPT
    + " Listen carefully to the attached voice note (which may be Urdu, Roman Urdu/mixed, or English). "
    "Return a faithful `transcript` field along with all extracted non-graphic physical and clothing traits."
)


def _format_engine_label(raw_engine: str) -> str:
    if raw_engine.startswith("gemini:"):
        model = raw_engine.split(":", 1)[1].split("(", 1)[0]
        return f"Gemini API ({model})"
    if raw_engine.startswith("groq:"):
        model = raw_engine.split(":", 1)[1]
        return f"Groq API ({model})"
    return "Local Rule Parser"


def _is_auth_mode_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "api key not valid",
            "api_key_invalid",
            "unauthorized",
            "401",
            "unauthenticated",
        )
    )


def _build_gemini_client(vertexai: bool):
    from google import genai
    from google.genai import types
    # Minimum allowed manual deadline in google-genai is 10s (10000ms)
    http_opts = types.HttpOptions(timeout=12000)
    if vertexai:
        return genai.Client(vertexai=True, api_key=GEMINI_API_KEY, http_options=http_opts)
    return genai.Client(api_key=GEMINI_API_KEY, http_options=http_opts)


def _make_config(schema: type[BaseModel], low_latency: bool = True):
    from google.genai import types
    kwargs: dict[str, Any] = {
        "response_mime_type": "application/json",
        "response_schema": schema,
        "temperature": 0.1,
    }
    if low_latency:
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
    return types.GenerateContentConfig(**kwargs)


def _call_gemini(
    notes: str,
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    audio_bytes: bytes | None = None,
    audio_mime: str | None = None,
    schema: type[BaseModel] = ExtractedProfile,
) -> tuple[BaseModel, str]:
    global _cached_vertex_mode, _vertex_disabled
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY not configured")

    from google.genai import types

    if audio_bytes and audio_mime:
        contents: list[Any] = [AUDIO_SYSTEM_PROMPT]
        if notes.strip():
            contents.append(f"Additional desk context:\n{notes}")
        contents.append(types.Part.from_bytes(data=audio_bytes, mime_type=audio_mime))
    else:
        contents = [f"{SYSTEM_PROMPT}\n\nIntake Notes:\n{notes}"]
        if image_bytes and image_mime:
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type=image_mime))

    config = _make_config(schema, low_latency=True)

    with _gemini_mode_lock:
        if _cached_vertex_mode is not None:
            modes_to_try = [_cached_vertex_mode]
        elif _vertex_disabled:
            modes_to_try = [False]
        else:
            modes_to_try = [False, True]

    models = [GEMINI_PRIMARY_MODEL]
    if GEMINI_FALLBACK_MODEL and GEMINI_FALLBACK_MODEL not in models:
        models.append(GEMINI_FALLBACK_MODEL)

    last_err: Exception | None = None
    for vertex_mode in modes_to_try:
        try:
            client = _build_gemini_client(vertexai=vertex_mode)
        except Exception as exc:
            last_err = exc
            continue
        for model_name in models:
            try:
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=config,
                    )
                except Exception as inner_exc:
                    if "thinking" in str(inner_exc).lower():
                        resp = client.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=_make_config(schema, low_latency=False),
                        )
                    else:
                        raise
                raw_text = (resp.text or "").strip()
                parsed = schema.model_validate_json(raw_text)
                with _gemini_mode_lock:
                    _cached_vertex_mode = vertex_mode
                mode_label = "vertexai" if vertex_mode else "standard"
                return parsed, f"gemini:{model_name}({mode_label})"
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                logger.warning("Gemini attempt failed (model=%s, vertex=%s): %s", model_name, vertex_mode, str(exc)[:220])
                if vertex_mode and ("service_disabled" in msg or "permission_denied" in msg):
                    with _gemini_mode_lock:
                        _vertex_disabled = True
                    break
                if "429" in msg or "quota" in msg or "503" in msg or "unavailable" in msg:
                    # On transient high-demand/503, try next model on standard mode, skip vertexai retry
                    if not vertex_mode:
                        continue
                    break
                if _is_auth_mode_error(exc) and not vertex_mode:
                    break
        if not vertex_mode and last_err is not None and not _is_auth_mode_error(last_err):
            # Don't burn extra latency trying Vertex AI if standard mode failed for 503/quota/payload
            break

    raise RuntimeError(f"All Gemini attempts failed: {last_err}")


def _call_groq(notes: str) -> tuple[ExtractedProfile, str]:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY not configured")

    schema_hint = json.dumps(ExtractedProfile.model_json_schema())
    payload = {
        "model": GROQ_MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\nReturn JSON matching schema: {schema_hint}"},
            {"role": "user", "content": f"Intake Notes:\n{notes}"},
        ],
    }
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    with httpx.Client(timeout=8.0) as client:
        resp = client.post(f"{GROQ_BASE_URL}/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    content = data["choices"][0]["message"]["content"]
    parsed = ExtractedProfile.model_validate_json(content)
    return parsed, f"groq:{GROQ_MODEL}"


# ---------------------------------------------------------------------------
# Tier 2: Deterministic Urdu / Roman Urdu / English Parser (Never fails)
# ---------------------------------------------------------------------------

COLOR_MAP: list[tuple[tuple[str, ...], str, str]] = [
    (("navy", "neela", "neeli", "gahraneela", "dark blue", "نیلا", "نیلی", "گہرا نیلا"), "navy", "#1E3A5F"),
    (("sky", "asmani", "light blue", "blue", "آسمانی"), "sky blue", "#38BDF8"),
    (("white", "safaid", "safed", "سفید"), "white", "#F8FAFC"),
    (("beige", "cream", "khaki", "badami", "kathi", "بےج", "کریم", "خاکی", "بادامی"), "beige", "#D6C7B2"),
    (("olive", "mehndi", "green", "hara", "hari", "sabz", "سبز", "ہرا", "زیتونی"), "olive", "#4D5D3C"),
    (("maroon", "mehroon", "burgundy", "red", "laal", "lal", "سرخ", "لال", "میرون"), "maroon", "#7F1D1D"),
    (("charcoal", "dark grey", "slate", "grey", "gray", "saleti", "سلیٹی", "گہرا سرمئی"), "charcoal", "#334155"),
    (("mustard", "yellow", "peela", "peeli", "زرد", "پیلا", "پیلی"), "mustard", "#CA8A04"),
    (("black", "kala", "kali", "سیاہ", "کالا", "کالی"), "black", "#1E293B"),
    (("brown", "bhoora", "bhoori", "coffee", "بھورا", "بھوری"), "brown", "#6B4423"),
    (("pink", "gulabi", "گلابی"), "pink", "#DB2777"),
]

KARACHI_ZONES: list[tuple[tuple[str, ...], str]] = [
    (("sohrab goth", "سہراب گوٹھ"), "Sohrab Goth"),
    (("north nazimabad", "نارتھ ناظم آباد"), "North Nazimabad"),
    (("nazimabad", "ناظم آباد"), "Nazimabad"),
    (("gulistan-e-johar", "gulistan e johar", "johar", "jauhar", "گلستان جوہر"), "Gulistan-e-Johar"),
    (("gulshan", "gulshan-e-iqbal", "13d", "13-d", "گلشن اقبال", "گلشن"), "Gulshan-e-Iqbal"),
    (("saddar", "empress market", "صدر"), "Saddar"),
    (("jpmc", "jinnah hospital", "cantonment", "cantt", "جناح"), "JPMC / Cantt"),
    (("civil hospital", "burns road", "سول ہسپتال"), "Civil Hospital"),
    (("korangi", "landhi", "کورنگی"), "Korangi"),
    (("lyari", "chakiwara", "لیاری"), "Lyari"),
    (("clifton", "teen talwar", "کلفٹن"), "Clifton"),
    (("dha", "defence", "ڈیفنس"), "Defence (DHA)"),
    (("malir", "ملیر"), "Malir"),
    (("shahrah-e-faisal", "shahrah e faisal", "ftc", "شاہراہ فیصل"), "Shahrah-e-Faisal"),
    (("orangi", "اورنگی"), "Orangi Town"),
    (("fb area", "federal b", "فیڈرل بی"), "Federal B Area"),
    (("kea mari", "kemari", "keamari", "کیماڑی"), "Keamari"),
]

TOP_GARMENTS: list[tuple[tuple[str, ...], str]] = [
    (("cardigan", "sweater", "sweter", "سوئیٹر"), "cardigan"),
    (("waistcoat", "waskat", "wasket", "واسکٹ"), "waistcoat"),
    (("shalwar kameez", "kameez", "qameez", "قمیض"), "shalwar kameez"),
    (("kurta", "کرتا"), "kurta"),
    (("jacket", "coat", "جیکٹ"), "jacket"),
    (("shirt", "t-shirt", "polo", "شرٹ"), "shirt"),
    (("abaya", "burqa", "عبایا"), "abaya"),
    (("shawl", "dupatta", "chadar", "شال", "دوپٹہ"), "shawl"),
]

BOTTOM_GARMENTS: list[tuple[tuple[str, ...], str]] = [
    (("shalwar", "شلوار"), "shalwar"),
    (("trouser", "pant", "pants", "jeans", "پینٹ"), "trousers"),
    (("pajama", "pyjama", "پاجامہ"), "pajama"),
    (("dhoti", "lungi"), "lungi"),
]


def deterministic_parse(notes: str) -> ExtractedProfile:
    text = notes or ""
    low = text.lower()

    gender: Literal["male", "female", "unknown"] = "unknown"
    if any(k in low for k in ("female", "woman", "lady", "khatoon", "aurat", "baji", "dadi", "nani", "mother", "amma", "girl", "bachi", "خاتون", "عورت", "والدہ", "بچی")):
        gender = "female"
    elif any(k in low for k in ("male", "man", "elderly", "walid", "abbu", "baba", "chacha", "uncle", "boy", "bacha", "buzurg", "مرد", "والد", "بابا", "بزرگ", "لڑکا")):
        gender = "male"

    age_min, age_max = 35, 50
    range_match = re.search(r"(\d{1,2})\s*[-–to]+\s*(\d{1,2})", low)
    single_age = re.search(r"(?:age|umar|saal|yrs?|years?)\s*[:\-]?\s*(\d{1,2})|(\d{1,2})\s*(?:saal|yrs?|years?\s*old)", low)
    if range_match:
        a, b = int(range_match.group(1)), int(range_match.group(2))
        if 1 <= a <= 100 and 1 <= b <= 100:
            age_min, age_max = min(a, b), max(a, b)
    elif single_age:
        val = int(single_age.group(1) or single_age.group(2))
        if 1 <= val <= 100:
            age_min, age_max = max(1, val - 4), min(100, val + 4)
    elif any(k in low for k in ("elderly", "buzurg", "walid", "dadi", "nani", "senior", "old", "بزرگ", "والد")):
        age_min, age_max = 58, 70
    elif any(k in low for k in ("child", "kid", "bacha", "bachi", "بچہ", "بچی")):
        age_min, age_max = 6, 12

    build: Literal["slim", "medium", "broad", "heavy"] = "medium"
    if any(k in low for k in ("slim", "thin", "patla", "weak", "دبلا", "پتلا")):
        build = "slim"
    elif any(k in low for k in ("heavy", "mota", "stout")):
        build = "heavy"
    elif any(k in low for k in ("broad", "tall", "lamba", "lambe")):
        build = "broad"

    hair_style = "short"
    if any(k in low for k in ("hijab", "dupatta", "chadar", "scarf", "حجاب", "دوپٹہ")):
        hair_style = "hijab"
    elif any(k in low for k in ("topi", "cap", "ٹوپی")):
        hair_style = "topi"
    elif any(k in low for k in ("bald", "ganja")):
        hair_style = "bald"
    elif any(k in low for k in ("grey hair", "white hair", "safaid baal", "safed baal")):
        hair_style = "short_grey"

    facial_hair = "none"
    if any(k in low for k in ("white beard", "safaid darhi", "safed darhi", "grey beard")):
        facial_hair = "white_beard"
    elif any(k in low for k in ("beard", "darhi", "daarhi", "داڑھی")):
        facial_hair = "beard"
    elif any(k in low for k in ("moustache", "mustache", "moonch")):
        facial_hair = "moustache"

    eyewear = any(k in low for k in ("glass", "glasses", "spectacle", "chashma", "ainak", "عینک", "چشمہ"))

    found_colors: list[tuple[str, str]] = []
    for keywords, name, hex_code in COLOR_MAP:
        if any(kw in low for kw in keywords):
            if (name, hex_code) not in found_colors:
                found_colors.append((name, hex_code))

    top_color_name, top_color_hex = found_colors[0] if found_colors else ("navy", "#1E3A5F")
    bottom_color_name, bottom_color_hex = found_colors[1] if len(found_colors) > 1 else ("charcoal", "#334155")

    top_garment = "shalwar kameez"
    for keywords, gname in TOP_GARMENTS:
        if any(kw in low for kw in keywords):
            top_garment = gname
            break

    bottom_garment = "shalwar"
    for keywords, gname in BOTTOM_GARMENTS:
        if any(kw in low for kw in keywords):
            bottom_garment = gname
            break

    pattern: Literal["solid", "striped", "checkered", "floral", "plain"] = "solid"
    if any(k in low for k in ("stripe", "striped", "dharidar", "lining")):
        pattern = "striped"
    elif any(k in low for k in ("check", "checkered", "plaid", "dabbi")):
        pattern = "checkered"
    elif any(k in low for k in ("floral", "print", "phool")):
        pattern = "floral"

    karachi_zone = "Karachi Central"
    for keywords, zname in KARACHI_ZONES:
        if any(kw in low for kw in keywords):
            karachi_zone = zname
            break

    markers: list[BodyMarker] = []
    if any(k in low for k in ("left forearm", "baayen haath", "bayen haath", "baye hath", "baayen bazu", "forearm scar", "بائیں بازو")):
        if any(k in low for k in ("scar", "zakham", "nishan", "زخم", "نشان")):
            markers.append(BodyMarker(zone="left_forearm", type="scar", note="Old healed linear scar on left forearm"))
    elif any(k in low for k in ("right forearm", "daayen haath", "dayen haath", "daye hath", "دائیں بازو")):
        if any(k in low for k in ("scar", "zakham", "nishan", "زخم", "نشان")):
            markers.append(BodyMarker(zone="right_forearm", type="scar", note="Healed scar noted on right forearm"))
    elif any(k in low for k in ("scar", "zakham", "nishan", "زخم")):
        markers.append(BodyMarker(zone="left_forearm", type="scar", note="Healed linear mark noted during intake"))

    if any(k in low for k in ("watch", "ghari", "ghadi", "گھڑی")):
        markers.append(BodyMarker(zone="left_wrist", type="watch", note="Analog wristwatch on left wrist"))
    if any(k in low for k in ("birthmark", "til", "mole", "تل")):
        markers.append(BodyMarker(zone="neck", type="birthmark", note="Distinctive small birthmark/mole"))
    if any(k in low for k in ("ring", "angoothi", "انگوٹھی")):
        markers.append(BodyMarker(zone="right_hand", type="ring", note="Metal ring logged in safe custody"))

    items: list[str] = []
    if any(k in low for k in ("silver watch", "chandi ghari")):
        items.append("Silver analog watch")
    elif any(k in low for k in ("watch", "ghari", "ghadi", "گھڑی")):
        items.append("Analog wristwatch")
    if any(k in low for k in ("chappal", "sandal", "sandals", "shoes", "joota", "چپل")):
        items.append("Chappal / sandals")
    if any(k in low for k in ("ring", "angoothi", "انگوٹھی")):
        items.append("Personal ring")
    if any(k in low for k in ("tasbeeh", "tasbih", "تسبیح")):
        items.append("Prayer beads (tasbeeh)")
    if any(k in low for k in ("bag", "wallet", "batwa", "بیگ")):
        items.append("Small wallet / pouch")
    if any(k in low for k in ("key", "chabi", "چابی")):
        items.append("House key ring")
    if eyewear:
        items.append("Prescription eyeglasses")

    gender_label = "Adult Male" if gender == "male" else "Adult Female" if gender == "female" else "Adult"
    summary_en = (
        f"{gender_label}, est. {age_min}–{age_max} yrs, found near {karachi_zone}. "
        f"Wearing {top_color_name} {top_garment} with {bottom_color_name} {bottom_garment}."
    )
    gender_ur = "مرد" if gender == "male" else "خاتون" if gender == "female" else "فرد"
    summary_ur = f"{karachi_zone} کے قریب سے ملنے والے {gender_ur}، اندازہ عمر {age_min} تا {age_max} سال، {top_color_name} {top_garment} میں ملبوس۔"

    return ExtractedProfile(
        gender=gender,
        age_min=age_min,
        age_max=age_max,
        build=build,
        hair_style=hair_style,
        facial_hair=facial_hair,
        eyewear=eyewear,
        top_garment=top_garment,
        top_color_name=top_color_name,
        top_color_hex=top_color_hex,
        bottom_garment=bottom_garment,
        bottom_color_name=bottom_color_name,
        bottom_color_hex=bottom_color_hex,
        pattern=pattern,
        body_markers=markers,
        items_found=items,
        karachi_zone=karachi_zone,
        summary_en=summary_en,
        summary_ur=summary_ur,
    )


def extract_profile_with_telemetry(
    notes: str,
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    allow_remote: bool = True,
) -> tuple[ExtractedProfile, dict[str, Any]]:
    """3-tier extraction returning (profile, telemetry). Never raises HTTP 500."""
    t0 = time.perf_counter()
    raw_engine = "local:deterministic_rules"
    profile: ExtractedProfile | None = None

    if allow_remote:
        try:
            res, raw_engine = _call_gemini(notes, image_bytes=image_bytes, image_mime=image_mime, schema=ExtractedProfile)
            profile = res  # type: ignore[assignment]
        except Exception as exc:
            logger.warning("Tier 0 Gemini failed, falling back to Groq: %s", str(exc)[:220])
            try:
                profile, raw_engine = _call_groq(notes)
            except Exception as g_exc:
                logger.warning("Tier 1 Groq failed, falling back to deterministic parser: %s", str(g_exc)[:220])

    if profile is None:
        profile = deterministic_parse(notes)
        raw_engine = "local:deterministic_rules"

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return profile, {
        "ai_engine": raw_engine,
        "ai_engine_used": _format_engine_label(raw_engine),
        "ai_latency_ms": latency_ms,
    }


def extract_profile(
    notes: str,
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    allow_remote: bool = True,
) -> tuple[ExtractedProfile, str]:
    """Backwards-compatible wrapper returning (profile, raw_engine_string)."""
    profile, tel = extract_profile_with_telemetry(
        notes, image_bytes=image_bytes, image_mime=image_mime, allow_remote=allow_remote
    )
    return profile, tel["ai_engine"]


def extract_profile_from_audio(
    audio_bytes: bytes,
    audio_mime: str = "audio/webm",
    context_notes: str = "",
) -> tuple[AudioExtractedProfile, dict[str, Any]]:
    """Native Gemini multimodal audio transcription + structured extraction in one call."""
    t0 = time.perf_counter()
    try:
        res, raw_engine = _call_gemini(
            notes=context_notes,
            audio_bytes=audio_bytes,
            audio_mime=audio_mime,
            schema=AudioExtractedProfile,
        )
        profile: AudioExtractedProfile = res  # type: ignore[assignment]
    except Exception as exc:
        logger.warning("Gemini multimodal audio failed (%s); falling back safely", str(exc)[:220])
        fallback = deterministic_parse(context_notes or "Elderly adult male Karachi welfare intake")
        transcript = context_notes.strip() or "[Audio received — live transcription temporarily unavailable, please type or retry]"
        profile = AudioExtractedProfile(**fallback.model_dump(), transcript=transcript)
        raw_engine = "local:deterministic_rules"

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return profile, {
        "ai_engine": raw_engine,
        "ai_engine_used": _format_engine_label(raw_engine),
        "ai_latency_ms": latency_ms,
    }
