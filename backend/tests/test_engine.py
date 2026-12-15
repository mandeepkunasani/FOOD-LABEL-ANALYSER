"""Unit tests for the deterministic layer: traffic lights, scoring, allergens, personal alerts."""
from app.services.nutrition import per_100, traffic_lights
from app.services.personalize import detect_allergens, may_contain, personal_alerts
from app.services.scoring import band_for, compute_score


def ing(name, rating="neutral", category="other", **kw):
    return {"name": name, "plain_name": name, "rating": rating, "category": category, "is_additive": kw.pop("is_additive", False), **kw}


def test_bands_match_readme_ranges():
    assert [band_for(s) for s in (100, 80, 79, 60, 59, 40, 39, 20, 19, 0)] == [
        "Excellent", "Excellent", "Good", "Good", "Fair", "Fair", "Poor", "Poor", "Very Poor", "Very Poor"]


def test_traffic_lights_food_thresholds():
    n = {"basis": "per_100g", "is_beverage": False, "fat_g": 3.0, "saturated_fat_g": 5.1, "sugars_g": 10, "salt_g": 1.5}
    lights = {g["key"]: g["light"] for g in traffic_lights(n)}
    assert lights == {"fat_g": "green", "saturated_fat_g": "red", "sugars_g": "amber", "salt_g": "amber"}


def test_traffic_lights_use_drink_thresholds():
    n = {"basis": "per_100ml", "is_beverage": True, "sugars_g": 12}
    assert traffic_lights(n)[0]["light"] == "red"  # >11.25 g/100 ml is red for drinks (would be amber for food)


def test_per_serving_is_normalised_and_sodium_converted():
    n = per_100({"basis": "per_serving", "serving_size_g": 25, "sugars_g": 5, "sodium_mg": 100})
    assert n["sugars_g"] == 20.0 and n["salt_g"] == 1.0  # 100 mg sodium/25 g -> 400 mg/100 g -> 1.0 g salt
    assert per_100({"basis": "per_serving", "sugars_g": 5}) is None  # unknown serving size can't be normalised


def test_whole_food_scores_excellent_and_junk_scores_low():
    oats = {"ingredients": [ing("Rolled oats", "good", "grain")], "nova_group": 1}
    score, band, _ = compute_score(oats, {"basis": "per_100g", "is_beverage": False, "fat_g": 7, "saturated_fat_g": 1.2,
                                          "sugars_g": 1, "salt_g": 0.01, "fiber_g": 10, "protein_g": 13})
    assert score >= 80 and band == "Excellent"

    junk = {"nova_group": 4, "ingredients": [
        ing("Sugar", "caution", "sugar"), ing("Partially hydrogenated oil", "avoid", "oil_fat"),
        ing("Maida", "caution", "refined_grain"), *[ing(f"E{n}", "caution", "colour", is_additive=True) for n in range(5)]]}
    score2, band2, breakdown = compute_score(junk, {"basis": "per_100g", "is_beverage": False, "sugars_g": 40, "salt_g": 2, "trans_fat_g": 1})
    assert score2 < 20 and band2 == "Very Poor"
    assert score2 == max(0, 100 + sum(b["points"] for b in breakdown))  # breakdown explains the score exactly


def test_allergen_detection_includes_indian_terms_and_keyword_fallback():
    found = detect_allergens([ing("Maida"), ing("Ghee"), ing("Besan")], "")
    assert {"gluten", "milk"} <= found


def test_gluten_free_oats_do_not_trigger_gluten():
    assert "gluten" not in detect_allergens([ing("Gluten-free oats")], "Gluten-free oats, honey")


def test_may_contain_statements():
    assert may_contain(["May contain traces of nuts and sesame"]) == {"tree_nut", "sesame"}
    assert may_contain(["Contains: milk"]) == set()


def test_personal_alerts_cover_allergy_diet_and_conditions():
    analysis = {"ingredients": [ing("Sugar", "caution", "sugar"), ing("Milk solids", allergens=["milk"], not_vegan=True),
                                ing("Onion powder", contains_onion_garlic_or_root=True)]}
    extraction = {"ingredients_text": "sugar, milk solids, onion powder", "allergen_statements": ["May contain peanuts"],
                  "nutrition": {"basis": "per_100g", "is_beverage": False, "sugars_g": 30, "salt_g": 2}}
    alerts = personal_alerts(analysis, extraction, {"allergies": ["milk", "peanut"], "diet": "jain",
                                                    "conditions": ["diabetes", "hypertension"], "avoid_ingredients": []})
    titles = [a["title"] for a in alerts]
    assert "Contains Milk / dairy" in titles
    assert "May contain traces of Peanut" in titles
    assert "Not suitable for a Jain diet" in titles
    assert any("Sugar" in t for t in titles) and "Salt content" in titles
    assert alerts[0]["severity"] == "danger"  # sorted by severity
    assert personal_alerts(analysis, extraction, None) == []
