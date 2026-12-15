"""Deterministic stand-in for Gemini, used ONLY by automated tests (AI_PROVIDER=fake).
It parses an ingredients list with simple rules so the whole pipeline can be tested offline.
It is blocked in production by config validation."""
import re
from collections.abc import AsyncIterator

from .base import AIError, AnalysisResult, ChatTurn
from .schema import IngredientAssessment, LabelAnalysis, NutritionFacts

RULES: list[tuple[str, dict]] = [
    (r"hydrogenated", dict(category="oil_fat", rating="avoid", ultra_processed_marker=True, reason="Source of trans fats.")),
    (r"palm", dict(category="oil_fat", rating="caution", reason="High in saturated fat.")),
    (r"sugar|glucose|fructose|syrup|dextrose", dict(category="sugar", rating="caution", reason="Added sugar.")),
    (r"aspartame|sucralose|acesulfame", dict(category="sweetener", rating="caution", is_additive=True, ultra_processed_marker=True, reason="Artificial sweetener.")),
    (r"maida|refined wheat|wheat flour", dict(category="refined_grain", rating="caution", allergens=["gluten"], reason="Refined flour, low in fibre.")),
    (r"whole ?wheat|oats|millet|ragi", dict(category="grain", rating="good", allergens=["gluten"], reason="Whole grain with fibre.")),
    (r"621|msg|monosodium", dict(category="flavour_enhancer", rating="caution", is_additive=True, e_number="E621", ultra_processed_marker=True, reason="Flavour enhancer.")),
    (r"milk|whey|cheese|butter|ghee", dict(category="dairy", rating="neutral", allergens=["milk"], not_vegan=True, reason="Dairy ingredient.")),
    (r"egg", dict(category="protein", rating="neutral", allergens=["egg"], not_vegan=True, reason="Egg protein.")),
    (r"peanut|groundnut", dict(category="whole_food", rating="good", allergens=["peanut"], reason="Nut with healthy fats.")),
    (r"soy", dict(category="protein", rating="neutral", allergens=["soy"], reason="Soy ingredient.")),
    (r"salt", dict(category="salt", rating="caution", reason="Adds sodium.")),
    (r"onion|garlic|potato", dict(category="whole_food", rating="good", contains_onion_garlic_or_root=True, reason="Vegetable.")),
    (r"gelatin|pork|lard", dict(category="protein", rating="neutral", not_vegetarian=True, not_vegan=True, halal_concern=True, reason="Animal-derived.")),
    (r"caffeine|coffee", dict(category="other", rating="neutral", contains_caffeine=True, reason="Contains caffeine.")),
    (r"colour|color|tartrazine|102|110|129", dict(category="colour", rating="caution", is_additive=True, reason="Synthetic colour.")),
    (r"tomato|carrot|spinach|lentil|chickpea|rice|nuts?|almond", dict(category="whole_food", rating="good", reason="Whole food.")),
]

NUM = r"([0-9]+(?:\.[0-9]+)?)"


def _assess(name: str) -> IngredientAssessment:
    base = dict(category="other", rating="neutral", reason="Common ingredient.", is_additive=False, ultra_processed_marker=False)
    for pattern, attrs in RULES:
        if re.search(pattern, name, re.I):
            base.update(attrs)
            break
    return IngredientAssessment(name=name, plain_name=name.title(), **base)


def _nutrition(text: str) -> NutritionFacts | None:
    m = re.search(r"nutrition(.*)$", text, re.I | re.S)
    if not m:
        return None
    text = m.group(1)
    def grab(label: str) -> float | None:
        m = re.search(r"(?:" + label + r")[^0-9]{0,20}" + NUM, text, re.I)
        return float(m.group(1)) if m else None

    values = dict(
        energy_kcal=grab(r"energy|calories"), fat_g=grab(r"(?<!saturated )(?<!trans )fat"),
        saturated_fat_g=grab(r"saturated"), sugars_g=grab(r"sugars?"), salt_g=grab(r"salt"),
        sodium_mg=grab(r"sodium"), protein_g=grab(r"protein"), fiber_g=grab(r"fib(?:re|er)"),
    )
    if not any(v is not None for v in values.values()):
        return None
    return NutritionFacts(basis="per_100g", is_beverage=False, **values)


def fake_analysis(text: str, hint: str | None) -> LabelAnalysis:
    if re.search(r"not a label|lorem ipsum", text, re.I):
        return LabelAnalysis(is_food_label=False, readable=True, ingredients_text="", ingredients=[], nova_group=1, summary="")
    m = re.search(r"ingredients?\s*:?(.*?)(?:nutrition|contains|may contain|$)", text, re.I | re.S)
    body = (m.group(1) if m else text).strip()
    parts = [p.strip(" .\n") for p in re.split(r",(?![^()]*\))|;", body) if p.strip(" .\n")][:40]
    names = [re.sub(r"\d+(\.\d+)?%", "", p).strip() for p in parts]
    if not names:
        return LabelAnalysis(is_food_label=True, readable=False, ingredients_text="", ingredients=[], nova_group=1, summary="")
    items = [_assess(n) for n in names if n]
    upf = sum(i.ultra_processed_marker for i in items)
    statements = [s.strip() for s in re.findall(r"((?:contains|may contain)[^.\n]*)", text, re.I)]
    return LabelAnalysis(
        is_food_label=True, readable=True, product_name=hint, brand=None, ingredients_text=body,
        allergen_statements=statements, nutrition=_nutrition(text), ingredients=items,
        nova_group=4 if upf else (3 if len(items) > 3 else 1),
        summary=f"Test analysis of {len(items)} ingredients.",
        positives=["Contains some whole foods"] if any(i.rating == "good" for i in items) else [],
        concerns=["Contains added sugar"] if any(i.category == "sugar" for i in items) else [],
        recommendations=["Enjoy in moderation."], healthier_alternatives=["A whole-food option with fewer additives."],
    )


class FakeProvider:
    name = "fake"
    model = "fake-test-model"

    async def analyse_image(self, image: bytes, mime_type: str, hint: str | None) -> AnalysisResult:
        sample = "Ingredients: Refined wheat flour (maida), sugar, palm oil, milk solids, salt, emulsifier (soy lecithin). Nutrition per 100g: energy 480 kcal, fat 20 g, saturated fat 9 g, sugars 25 g, salt 0.9 g, protein 7 g"
        return AnalysisResult(fake_analysis(sample, hint or "Sample biscuits"), self.model)

    async def analyse_text(self, text: str, hint: str | None) -> AnalysisResult:
        if "trigger ai error" in text.lower():
            raise AIError("The AI service is busy or your Gemini quota is used up. Please try again shortly.", 429, "AI_RATE_LIMITED")
        return AnalysisResult(fake_analysis(text, hint), self.model)

    async def chat_stream(self, system: str, history: list[ChatTurn], message: str) -> AsyncIterator[str]:
        reply = f"(test reply) You asked: {message}. Based on this product's analysis, enjoy it in moderation."
        for word in reply.split(" "):
            yield word + " "
