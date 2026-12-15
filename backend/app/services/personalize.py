"""Personal alerts from the user's health profile. Computed on read, so editing the profile
immediately updates the advice on every past scan."""
import re
from typing import Literal, TypedDict

from ..vocab import ALLERGEN_KEYWORDS, ALLERGENS, CONDITIONS
from .nutrition import per_100, traffic_lights

Severity = Literal["danger", "warning", "info"]


class Alert(TypedDict):
    severity: Severity
    title: str
    detail: str


def _kw(text: str, word: str) -> bool:
    # whole word, allowing plurals ("peanut" matches "peanuts", "cashew" matches "cashews")
    return re.search(r"(?<![a-z])" + re.escape(word) + r"(?:s|es)?(?![a-z])", text, re.I) is not None


def detect_allergens(ingredients: list[dict], ingredients_text: str) -> set[str]:
    """Union of allergens tagged by the AI and a keyword scan of the label text (defence in depth)."""
    found = {a for i in ingredients for a in i.get("allergens", [])}
    haystack = " ".join([ingredients_text or "", *[i.get("name", "") for i in ingredients]]).lower()
    for code, words in ALLERGEN_KEYWORDS.items():
        if any(_kw(haystack, w) for w in words):
            found.add(code)
    # "Gluten-free oats" etc. shouldn't trigger gluten.
    if "gluten" in found and re.search(r"gluten[- ]free", haystack) and not any(_kw(haystack, w) for w in ("wheat", "barley", "rye", "maida", "atta")):
        found.discard("gluten")
    return found


def may_contain(statements: list[str]) -> set[str]:
    """Allergens mentioned only as 'may contain / traces' (cross-contamination)."""
    out: set[str] = set()
    for s in statements:
        if re.search(r"may contain|traces?|same (factory|facility|line)", s, re.I):
            for code, words in ALLERGEN_KEYWORDS.items():
                if any(_kw(s, w) for w in words) or (code == "tree_nut" and re.search(r"\bnuts?\b", s, re.I)):
                    out.add(code)
    return out


def personal_alerts(scan_analysis: dict, extraction: dict, profile: dict | None) -> list[Alert]:
    if not profile:
        return []
    ingredients: list[dict] = scan_analysis.get("ingredients", [])
    text = extraction.get("ingredients_text", "")
    statements = extraction.get("allergen_statements", [])
    nutrition = extraction.get("nutrition")
    alerts: list[Alert] = []

    contains = detect_allergens(ingredients, text)
    traces = may_contain(statements) - contains
    for a in profile.get("allergies", []):
        if a in contains:
            names = [i["name"] for i in ingredients if a in i.get("allergens", [])][:3]
            alerts.append({"severity": "danger", "title": f"Contains {ALLERGENS.get(a, a)}",
                           "detail": f"You listed a {ALLERGENS.get(a, a).lower()} allergy." + (f" Found in: {', '.join(names)}." if names else "")})
        elif a in traces:
            alerts.append({"severity": "warning", "title": f"May contain traces of {ALLERGENS.get(a, a)}",
                           "detail": "The label warns about possible cross-contamination."})

    avoid = [w.lower() for w in profile.get("avoid_ingredients", [])]
    for w in avoid:
        hit = next((i["name"] for i in ingredients if w and w in i.get("name", "").lower()), None)
        if hit:
            alerts.append({"severity": "warning", "title": f"Contains {hit}", "detail": f"You asked to avoid “{w}”."})

    diet = profile.get("diet", "none")
    def flagged(field: str) -> list[str]:
        return [i["name"] for i in ingredients if i.get(field)][:3]
    if diet == "vegan" and (hits := flagged("not_vegan")):
        alerts.append({"severity": "danger", "title": "Not vegan", "detail": f"Animal-derived: {', '.join(hits)}."})
    if diet in ("vegetarian", "jain") and (hits := flagged("not_vegetarian")):
        alerts.append({"severity": "danger", "title": "Not vegetarian", "detail": f"Non-vegetarian: {', '.join(hits)}."})
    if diet == "jain" and (hits := flagged("contains_onion_garlic_or_root")):
        alerts.append({"severity": "warning", "title": "Not suitable for a Jain diet", "detail": f"Contains: {', '.join(hits)}."})
    if diet == "halal" and (hits := flagged("halal_concern")):
        alerts.append({"severity": "warning", "title": "Halal concern", "detail": f"Check the source of: {', '.join(hits)}."})

    lights = {g["key"]: g for g in traffic_lights(nutrition)}
    n = per_100(nutrition) or {}
    conditions = set(profile.get("conditions", []))
    sugars = lights.get("sugars_g")
    has_sweetener = any(i.get("category") == "sweetener" for i in ingredients)
    has_sugar_top = any(i.get("category") == "sugar" for i in ingredients[:3])

    if "diabetes" in conditions:
        if sugars and sugars["light"] != "green":
            alerts.append({"severity": "danger" if sugars["light"] == "red" else "warning", "title": "Sugar content matters for blood sugar",
                           "detail": f"{sugars['value']} g sugars per 100 — {sugars['light']} on the traffic-light scale."})
        elif has_sugar_top:
            alerts.append({"severity": "warning", "title": "Sugar is a main ingredient", "detail": "It appears in the first three ingredients."})
        if any(i.get("category") == "refined_grain" for i in ingredients[:3]):
            alerts.append({"severity": "info", "title": "Refined flour", "detail": "Refined grains raise blood sugar faster than whole grains."})
    if "hypertension" in conditions or "kidney_disease" in conditions:
        salt = lights.get("salt_g")
        if salt and salt["light"] != "green":
            alerts.append({"severity": "danger" if salt["light"] == "red" else "warning", "title": "Salt content",
                           "detail": f"{salt['value']} g salt per 100 ({salt['light']}). {CONDITIONS['hypertension'] if 'hypertension' in conditions else 'Kidney health'} benefits from limiting sodium."})
    if "kidney_disease" in conditions:
        phos = [i["name"] for i in ingredients if re.search(r"phosphat|e ?33[89]|e ?34[01]|e ?450|e ?451|e ?452|ins ?45[0-2]", (i.get("name", "") + " " + (i.get("e_number") or "")), re.I)][:3]
        if phos:
            alerts.append({"severity": "warning", "title": "Phosphate additives", "detail": f"Often restricted in kidney disease: {', '.join(phos)}."})
    if "high_cholesterol" in conditions:
        sat = lights.get("saturated_fat_g")
        if sat and sat["light"] != "green":
            alerts.append({"severity": "danger" if sat["light"] == "red" else "warning", "title": "Saturated fat",
                           "detail": f"{sat['value']} g per 100 ({sat['light']})."})
        if (n.get("trans_fat_g") or 0) > 0.2 or any(re.search(r"hydrogenated|vanaspati", i.get("name", ""), re.I) for i in ingredients):
            alerts.append({"severity": "danger", "title": "Trans fats", "detail": "Hydrogenated oils / vanaspati raise LDL cholesterol."})
    if "celiac" in conditions and "gluten" in contains:
        alerts.append({"severity": "danger", "title": "Contains gluten", "detail": "Not safe for celiac disease."})
    elif "celiac" in conditions and "gluten" in traces:
        alerts.append({"severity": "warning", "title": "Gluten cross-contamination risk", "detail": "The label says it may contain gluten."})
    if "lactose_intolerance" in conditions and "milk" in contains:
        alerts.append({"severity": "warning", "title": "Contains dairy", "detail": "May cause symptoms if you're lactose intolerant."})
    if "pregnancy" in conditions:
        if caf := flagged("contains_caffeine"):
            alerts.append({"severity": "warning", "title": "Contains caffeine", "detail": f"Limit caffeine during pregnancy ({', '.join(caf)})."})
        if has_sweetener:
            alerts.append({"severity": "info", "title": "Artificial sweeteners", "detail": "Discuss regular intake with your doctor."})
    if "weight_loss" in conditions:
        kcal = n.get("energy_kcal")
        if kcal and kcal >= 400:
            alerts.append({"severity": "warning", "title": "Energy-dense", "detail": f"{round(kcal)} kcal per 100 — watch portion size."})
        elif sugars and sugars["light"] == "red":
            alerts.append({"severity": "warning", "title": "High sugar", "detail": "Sugary foods make calorie goals harder."})

    order = {"danger": 0, "warning": 1, "info": 2}
    return sorted(alerts, key=lambda a: order[a["severity"]])
