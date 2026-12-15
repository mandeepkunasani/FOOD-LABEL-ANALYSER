"""Transparent, deterministic health score (0-100).

The AI classifies ingredients; this module turns that into a score with a visible breakdown,
so the number is reproducible and explainable rather than "the model said 63".
"""
from typing import TypedDict

from .nutrition import per_100, traffic_lights

BANDS = [(80, "Excellent"), (60, "Good"), (40, "Fair"), (20, "Poor"), (0, "Very Poor")]


class Adjustment(TypedDict):
    label: str
    points: int


def band_for(score: int) -> str:
    for threshold, name in BANDS:
        if score >= threshold:
            return name
    return "Very Poor"


def _capped(label: str, count: int, each: int, cap: int) -> Adjustment | None:
    if count <= 0:
        return None
    pts = max(cap, count * each) if each < 0 else min(cap, count * each)
    return {"label": f"{label} ×{count}", "points": pts}


def compute_score(analysis: dict, nutrition: dict | None) -> tuple[int, str, list[Adjustment]]:
    ingredients: list[dict] = analysis.get("ingredients", [])
    adj: list[Adjustment] = []

    avoid = sum(1 for i in ingredients if i.get("rating") == "avoid")
    caution = sum(1 for i in ingredients if i.get("rating") == "caution")
    good = sum(1 for i in ingredients if i.get("rating") == "good")
    additives = sum(1 for i in ingredients if i.get("is_additive"))

    for a in (
        _capped("Ingredients to avoid", avoid, -12, -40),
        _capped("Ingredients to limit", caution, -4, -20),
        _capped("Beneficial whole-food ingredients", good, 2, 10),
        _capped("Additives beyond the first three", max(0, additives - 3), -2, -10),
    ):
        if a:
            adj.append(a)

    # Ingredients are listed by weight: problem ingredients near the top matter more.
    top = ingredients[:3]
    heavy = sum(1 for i in top if i.get("rating") in ("avoid", "caution") and i.get("category") in ("sugar", "refined_grain", "oil_fat", "sweetener"))
    if heavy:
        adj.append({"label": "Sugar / refined flour / fat among the first 3 ingredients", "points": max(-8, -4 * heavy)})

    nova = analysis.get("nova_group")
    nova_pts = {1: 5, 2: 0, 3: -5, 4: -15}.get(nova or 0)
    if nova_pts:
        adj.append({"label": f"Processing level NOVA {nova}", "points": nova_pts})

    for g in traffic_lights(nutrition):
        pts = {"red": -7, "amber": -3, "green": 2}[g["light"]]
        adj.append({"label": f"{g['label']} {g['light']} ({g['value']} g/100)", "points": pts})

    n = per_100(nutrition) or {}
    fiber = n.get("fiber_g")
    if fiber is not None and fiber >= 3:
        adj.append({"label": f"Fibre {'high' if fiber >= 6 else 'source'} ({fiber} g/100)", "points": 5 if fiber >= 6 else 2})
    protein = n.get("protein_g")
    if protein is not None and protein >= 10:
        adj.append({"label": f"Good protein ({protein} g/100)", "points": 3})
    trans = n.get("trans_fat_g")
    if trans is not None and trans > 0.2:
        adj.append({"label": f"Trans fat present ({trans} g/100)", "points": -10})

    score = max(0, min(100, 100 + sum(a["points"] for a in adj)))
    return score, band_for(score), adj
