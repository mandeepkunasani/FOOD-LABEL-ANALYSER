"""Structured output Gemini must return. The SDK turns this Pydantic model into a JSON schema,
so the response is guaranteed to parse into these types."""
from typing import Literal

from pydantic import BaseModel, Field

Rating = Literal["good", "neutral", "caution", "avoid"]
Category = Literal[
    "whole_food", "grain", "refined_grain", "sugar", "sweetener", "oil_fat", "protein", "dairy", "salt",
    "preservative", "colour", "flavouring", "flavour_enhancer", "emulsifier", "thickener", "acidity_regulator",
    "raising_agent", "antioxidant", "vitamin_mineral", "other",
]
AllergenCode = Literal[
    "milk", "egg", "peanut", "tree_nut", "gluten", "soy", "fish", "shellfish", "mollusc", "sesame", "mustard",
    "celery", "sulphites", "lupin",
]


class NutritionFacts(BaseModel):
    basis: Literal["per_100g", "per_100ml", "per_serving", "unknown"] = Field(
        description="What the numbers refer to. Prefer the per 100 g / 100 ml column when the label has both."
    )
    is_beverage: bool = Field(description="True for drinks (values usually per 100 ml).")
    serving_size_g: float | None = Field(None, description="Serving size in g or ml, if printed.")
    energy_kcal: float | None = None
    fat_g: float | None = None
    saturated_fat_g: float | None = None
    trans_fat_g: float | None = None
    carbohydrate_g: float | None = None
    sugars_g: float | None = Field(None, description="Total sugars.")
    added_sugars_g: float | None = None
    fiber_g: float | None = None
    protein_g: float | None = None
    salt_g: float | None = None
    sodium_mg: float | None = None


class IngredientAssessment(BaseModel):
    name: str = Field(description="Ingredient as written on the label (cleaned, no percentages).")
    plain_name: str = Field(description="Everyday name, e.g. 'Monosodium glutamate' for E621.")
    e_number: str | None = Field(None, description="E-number / INS code if it is a food additive, e.g. 'E621' or 'INS 621'.")
    category: Category
    rating: Rating = Field(
        description="good = beneficial whole food; neutral = harmless; caution = fine occasionally / limit; "
        "avoid = strong evidence of harm or banned/restricted in some regions."
    )
    reason: str = Field(description="One or two plain-English sentences explaining the rating.")
    is_additive: bool
    ultra_processed_marker: bool = Field(
        description="True for industrial ingredients typical of ultra-processed food (e.g. hydrogenated oils, "
        "protein isolates, maltodextrin, flavour enhancers, emulsifiers, artificial sweeteners)."
    )
    allergens: list[AllergenCode] = Field(default_factory=list)
    not_vegetarian: bool = False
    not_vegan: bool = False
    contains_onion_garlic_or_root: bool = Field(False, description="Relevant for Jain diets.")
    halal_concern: bool = Field(False, description="Pork, alcohol, non-halal gelatin/animal fats, etc.")
    contains_caffeine: bool = False
    percentage: float | None = Field(None, description="Percentage if the label states one.")


class LabelAnalysis(BaseModel):
    is_food_label: bool = Field(description="False if the image/text is not a food ingredients list or nutrition label.")
    readable: bool = Field(description="False if the ingredients list is too blurry, cut off or unreadable.")
    product_name: str | None = None
    brand: str | None = None
    ingredients_text: str = Field(description="The full ingredients list as printed (transcribed verbatim).")
    allergen_statements: list[str] = Field(
        default_factory=list, description="Lines like 'Contains: milk, soy' or 'May contain traces of nuts'."
    )
    nutrition: NutritionFacts | None = Field(None, description="Only if a nutrition table is visible/provided.")
    ingredients: list[IngredientAssessment] = Field(description="Every ingredient, in label order (largest first).")
    nova_group: int = Field(
        ge=1, le=4,
        description="NOVA processing level: 1 unprocessed, 2 culinary ingredient, 3 processed, 4 ultra-processed."
    )
    summary: str = Field(description="2-3 sentence overview of how healthy this product is and why.")
    positives: list[str] = Field(default_factory=list, max_length=6)
    concerns: list[str] = Field(default_factory=list, max_length=6)
    recommendations: list[str] = Field(default_factory=list, max_length=5, description="Practical advice on consumption.")
    healthier_alternatives: list[str] = Field(default_factory=list, max_length=5)
