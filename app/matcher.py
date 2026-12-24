"""Hybrid matching engine: deterministic hard-filter + multilingual semantic ranker.

NEVER declares a 'Confirmed Match'. Always returns confidence_band (High | Medium | Low),
matched_traits, and unconfirmed_traits.
"""

from __future__ import annotations

from typing import Any

from app.ai_engine import deterministic_parse

# Bidirectional multilingual synonym groups (English <-> Roman Urdu <-> Urdu)
SYNONYM_GROUPS: list[tuple[str, set[str]]] = [
    ("navy", {"navy", "dark blue", "neela", "neeli", "gahraneela", "نیلا", "نیلی"}),
    ("white", {"white", "safaid", "safed", "off white", "سفید"}),
    ("beige", {"beige", "cream", "khaki", "badami", "kathi", "بےج", "کریم", "خاکی"}),
    ("olive", {"olive", "green", "mehndi", "hara", "hari", "sabz", "سبز", "زیتونی"}),
    ("maroon", {"maroon", "burgundy", "red", "laal", "lal", "سرخ", "لال"}),
    ("charcoal", {"charcoal", "dark grey", "grey", "gray", "saleti", "سلیٹی"}),
    ("sky", {"sky", "sky blue", "light blue", "asmani", "آسمانی"}),
    ("mustard", {"mustard", "yellow", "peela", "peeli", "پیلا", "پیلی"}),
    ("sweater", {"sweater", "cardigan", "sweter", "jersey", "سوئیٹر"}),
    ("kameez", {"kameez", "qameez", "kurta", "shalwar kameez", "قمیض", "کرتا"}),
    ("waistcoat", {"waistcoat", "waskat", "wasket", "vest", "واسکٹ"}),
    ("shawl", {"shawl", "dupatta", "chadar", "شال", "دوپٹہ"}),
    ("watch", {"watch", "wristwatch", "silver watch", "ghari", "ghadi", "گھڑی"}),
    ("scar", {"scar", "healed scar", "mark", "zakham", "nishan", "زخم", "نشان"}),
    ("left_forearm", {"left forearm", "left arm", "baayen haath", "bayen haath", "baayen bazu", "baye hath", "بائیں بازو"}),
    ("glasses", {"glasses", "eyewear", "spectacles", "chashma", "ainak", "عینک", "چشمہ"}),
    ("chappal", {"chappal", "sandal", "sandals", "peshawari", "چپل"}),
    ("ring", {"ring", "angoothi", "انگوٹھی"}),
    ("hijab", {"hijab", "headscarf", "dupatta", "حجاب", "دوپٹہ"}),
]

# Karachi district/zone adjacency matrix for proximity scoring
ZONE_GROUPS: dict[str, set[str]] = {
    "central": {"North Nazimabad", "Nazimabad", "Federal B Area", "Sohrab Goth", "Karachi Central"},
    "south": {"Saddar", "JPMC / Cantt", "Civil Hospital", "Lyari", "Clifton", "Defence (DHA)", "Keamari"},
    "east": {"Gulshan-e-Iqbal", "Gulistan-e-Johar", "Shahrah-e-Faisal", "Sohrab Goth"},
    "korangi_malir": {"Korangi", "Malir", "Shahrah-e-Faisal"},
    "west": {"Orangi Town", "Keamari", "Lyari"},
}


def _zone_proximity(query_zone: str, case_zone: str) -> float:
    if not query_zone or query_zone == "Karachi Central":
        return 0.0
    qz = query_zone.lower()
    cz = (case_zone or "").lower()
    if qz == cz or qz in cz or cz in qz:
        return 1.0
    for zones in ZONE_GROUPS.values():
        lowered = {z.lower() for z in zones}
        if any(qz in z or z in qz for z in lowered) and any(cz in z or z in cz for z in lowered):
            return 0.55
    return 0.0


def _canonical_concepts(text: str) -> set[str]:
    low = (text or "").lower()
    found: set[str] = set()
    for concept, terms in SYNONYM_GROUPS:
        if any(term in low for term in terms):
            found.add(concept)
    return found


def _age_overlap(a_min: int, a_max: int, b_min: int, b_max: int) -> bool:
    return max(a_min, b_min) <= min(a_max, b_max) + 5


def _case_searchable_text(case: dict[str, Any]) -> str:
    markers = " ".join(
        f"{m.get('zone', '')} {m.get('type', '')} {m.get('note', '')}"
        for m in case.get("body_markers", [])
    )
    items = " ".join(case.get("items_found", []))
    return " ".join([
        case.get("case_id", ""),
        case.get("karachi_zone", ""),
        case.get("area_detail", ""),
        case.get("facility_name", ""),
        case.get("gender", ""),
        case.get("top_garment", ""),
        case.get("top_color_name", ""),
        case.get("bottom_garment", ""),
        case.get("bottom_color_name", ""),
        case.get("pattern", ""),
        case.get("hair_style", ""),
        case.get("facial_hair", ""),
        case.get("summary_en", ""),
        case.get("summary_ur", ""),
        markers,
        items,
        "glasses eyewear" if case.get("eyewear") else "",
    ])


def rank_cases(cases: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    q = (query or "").strip()
    if not q:
        results = []
        for idx, c in enumerate(cases):
            band = c.get("default_confidence_band") or ("High" if idx < 2 else "Medium" if idx < 4 else "Low")
            item = dict(c)
            item["confidence_band"] = band
            item["match_score"] = c.get("default_score") or (88 if band == "High" else 68 if band == "Medium" else 46)
            item["matched_traits"] = c.get("default_matched_traits") or [
                f"{c.get('top_color_name', 'Clothing').title()} {c.get('top_garment', '').title()}".strip(),
                f"Zone: {c.get('karachi_zone', 'Karachi')}",
            ]
            item["unconfirmed_traits"] = c.get("default_unconfirmed_traits") or _default_unconfirmed(c)
            results.append(item)
        return results

    parsed_q = deterministic_parse(q)
    q_concepts = _canonical_concepts(q)
    q_low = q.lower()
    explicit_age = any(tok in q_low for tok in ("age", "umar", "saal", "yrs", "years", "elderly", "buzurg", "child", "bacha", "bachi"))
    explicit_zone = any(
        tok in q_low
        for tok in (
            "saddar", "sohrab", "nazimabad", "johar", "jauhar", "gulshan", "jpmc", "civil",
            "korangi", "lyari", "clifton", "dha", "defence", "malir", "faisal", "orangi",
            "صدر", "سہراب", "ناظم آباد", "گلشن", "لیاری", "کورنگی", "کلفٹن",
        )
    )

    ranked: list[dict[str, Any]] = []
    for c in cases:
        score = 20
        matched: list[str] = []
        unconfirmed: list[str] = []

        # Step A: Deterministic hard-filter / compatibility
        q_gender = parsed_q.gender
        c_gender = c.get("gender", "unknown")
        if q_gender != "unknown":
            if c_gender == q_gender:
                score += 18
                matched.append(f"Gender: {c_gender.title()}")
            elif c_gender != "unknown":
                score -= 22
                unconfirmed.append("Gender Mismatch")

        if explicit_age:
            if _age_overlap(parsed_q.age_min, parsed_q.age_max, int(c.get("age_min", 20)), int(c.get("age_max", 80))):
                score += 14
                matched.append(f"Age {c.get('age_min')}–{c.get('age_max')}")
            else:
                score -= 10
                unconfirmed.append("Age Range Unconfirmed")

        if explicit_zone:
            prox = _zone_proximity(parsed_q.karachi_zone, c.get("karachi_zone", ""))
            if prox >= 0.99:
                score += 22
                matched.append(f"Area: {c.get('karachi_zone')}")
            elif prox > 0.4:
                score += 10
                matched.append(f"Nearby District: {c.get('karachi_zone')}")
            else:
                unconfirmed.append(f"Different Zone ({c.get('karachi_zone')})")

        # Step B: Semantic multilingual cross-check
        c_text = _case_searchable_text(c)
        c_low = c_text.lower()
        c_concepts = _canonical_concepts(c_text)
        overlap = q_concepts & c_concepts
        for concept in sorted(overlap):
            score += 13
            label = concept.replace("_", " ").title()
            if label not in matched:
                matched.append(label)

        # Direct token hits (e.g., Case ID, specific landmarks)
        for token in [t for t in q_low.replace(",", " ").replace("•", " ").split() if len(t) >= 3]:
            if token in c_low and token not in {"the", "and", "for", "with", "from", "was", "hai", "aur", "mein", "tha", "thi", "pehni", "pehna"}:
                score += 6

        if c.get("case_id", "").lower() in q_low:
            score = 96
            matched.insert(0, f"Case ID: {c.get('case_id')}")

        if not matched:
            matched.append(f"{c.get('top_color_name', '').title()} {c.get('top_garment', '').title()}".strip())

        unconfirmed.extend(_default_unconfirmed(c))
        # Deduplicate preserving order
        seen = set()
        dedup_unconfirmed = []
        for u in unconfirmed:
            if u not in seen:
                seen.add(u)
                dedup_unconfirmed.append(u)

        clamped = max(18, min(96, score))
        if clamped >= 70:
            band = "High"
        elif clamped >= 45:
            band = "Medium"
        else:
            band = "Low"

        item = dict(c)
        item["match_score"] = clamped
        item["confidence_band"] = band
        item["matched_traits"] = matched[:4]
        item["unconfirmed_traits"] = dedup_unconfirmed[:2]
        ranked.append(item)

    ranked.sort(key=lambda x: x["match_score"], reverse=True)
    return ranked


def _default_unconfirmed(case: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if case.get("nadra_biometric_status") != "NADRA Verified":
        out.append("NADRA Biometric")
    if not case.get("sfdl_sample_code"):
        out.append("SFDL Sample")
    if not out:
        out.append("Family Desk Verification")
    return out
