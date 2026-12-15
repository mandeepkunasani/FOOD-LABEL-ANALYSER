"""Front-of-pack traffic lights using the UK FSA / Department of Health thresholds.

Values are normalised to per 100 g (food) or per 100 ml (drinks) before grading.
Reference: UK "Guide to creating a front of pack nutrition label" (2016 update).
"""
from typing import Literal, TypedDict

Light = Literal["green", "amber", "red"]

# (low_max, high_min): <= low_max is green, > high_min is red, otherwise amber.
FOOD = {"fat_g": (3.0, 17.5), "saturated_fat_g": (1.5, 5.0), "sugars_g": (5.0, 22.5), "salt_g": (0.3, 1.5)}
DRINK = {"fat_g": (1.5, 8.75), "saturated_fat_g": (0.75, 2.5), "sugars_g": (2.5, 11.25), "salt_g": (0.3, 0.75)}
LABELS = {"fat_g": "Fat", "saturated_fat_g": "Saturated fat", "sugars_g": "Sugars", "salt_g": "Salt"}


class Graded(TypedDict):
    key: str
    label: str
    value: float
    unit: str
    light: Light


def per_100(nutrition: dict | None) -> dict | None:
    """Return nutrition values per 100 g/ml, converting from per-serving when the serving size is known.
    Also derives salt from sodium (salt = sodium × 2.5)."""
    if not nutrition:
        return None
    n = dict(nutrition)
    basis = n.get("basis", "unknown")
    if basis == "per_serving":
        size = n.get("serving_size_g")
        if not size or size <= 0:
            return None  # can't normalise reliably
        factor = 100.0 / size
        for k, v in list(n.items()):
            if k.endswith(("_g", "_mg", "_kcal")) and k != "serving_size_g" and isinstance(v, (int, float)):
                n[k] = round(v * factor, 2)
    elif basis == "unknown":
        return None
    if n.get("salt_g") is None and n.get("sodium_mg") is not None:
        n["salt_g"] = round(n["sodium_mg"] * 2.5 / 1000, 2)
    return n


def traffic_lights(nutrition: dict | None) -> list[Graded]:
    n = per_100(nutrition)
    if not n:
        return []
    table = DRINK if n.get("is_beverage") else FOOD
    out: list[Graded] = []
    for key, (low, high) in table.items():
        v = n.get(key)
        if v is None:
            continue
        light: Light = "green" if v <= low else "red" if v > high else "amber"
        out.append({"key": key, "label": LABELS[key], "value": round(float(v), 2), "unit": "g", "light": light})
    return out
