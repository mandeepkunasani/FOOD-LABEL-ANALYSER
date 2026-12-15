"""Controlled vocabularies shared by the AI schema, personalisation and the frontend forms."""

ALLERGENS: dict[str, str] = {
    "milk": "Milk / dairy",
    "egg": "Egg",
    "peanut": "Peanut",
    "tree_nut": "Tree nuts",
    "gluten": "Gluten (wheat, barley, rye)",
    "soy": "Soy",
    "fish": "Fish",
    "shellfish": "Crustacean shellfish",
    "mollusc": "Molluscs",
    "sesame": "Sesame",
    "mustard": "Mustard",
    "celery": "Celery",
    "sulphites": "Sulphites",
    "lupin": "Lupin",
}

DIETS: dict[str, str] = {
    "none": "No restriction",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "jain": "Jain (no onion, garlic, root vegetables)",
    "halal": "Halal",
}

CONDITIONS: dict[str, str] = {
    "diabetes": "Diabetes / blood-sugar control",
    "hypertension": "High blood pressure",
    "high_cholesterol": "High cholesterol",
    "celiac": "Celiac disease",
    "lactose_intolerance": "Lactose intolerance",
    "pregnancy": "Pregnancy",
    "weight_loss": "Weight management",
    "kidney_disease": "Kidney disease",
}

INGREDIENT_CATEGORIES = [
    "whole_food",
    "grain",
    "refined_grain",
    "sugar",
    "sweetener",
    "oil_fat",
    "protein",
    "dairy",
    "salt",
    "preservative",
    "colour",
    "flavouring",
    "flavour_enhancer",
    "emulsifier",
    "thickener",
    "acidity_regulator",
    "raising_agent",
    "antioxidant",
    "vitamin_mineral",
    "other",
]

# Keyword fallback so allergens are caught even if the model misses one.
# Includes common Indian label terms (maida, atta, ghee, paneer, besan…).
ALLERGEN_KEYWORDS: dict[str, list[str]] = {
    "milk": ["milk", "whey", "casein", "caseinate", "lactose", "butter", "cream", "cheese", "ghee", "curd", "yoghurt",
             "yogurt", "paneer", "khoa", "khoya", "milk solids", "skimmed milk", "buttermilk", "lactalbumin"],
    "egg": ["egg", "albumen", "albumin", "ovalbumin", "lysozyme", "mayonnaise"],
    "peanut": ["peanut", "groundnut", "arachis"],
    "tree_nut": ["almond", "cashew", "walnut", "pistachio", "hazelnut", "pecan", "macadamia", "brazil nut", "badam", "kaju"],
    "gluten": ["wheat", "barley", "rye", "malt", "semolina", "maida", "atta", "spelt", "suji", "sooji", "rava", "oats",
               "gluten", "couscous", "bulgur", "triticale"],
    "soy": ["soy", "soya", "lecithin (soy", "tofu", "edamame", "e322 (soy"],
    "fish": ["fish", "anchovy", "tuna", "salmon", "cod", "sardine"],
    "shellfish": ["shrimp", "prawn", "crab", "lobster", "crustacean"],
    "mollusc": ["mussel", "oyster", "squid", "clam", "scallop", "mollusc"],
    "sesame": ["sesame", "til", "tahini", "gingelly"],
    "mustard": ["mustard", "sarson", "rai"],
    "celery": ["celery", "celeriac"],
    "sulphites": ["sulphite", "sulfite", "sulphur dioxide", "sulfur dioxide", "metabisulphite", "e220", "e221", "e222",
                  "e223", "e224", "e226", "e227", "e228"],
    "lupin": ["lupin", "lupine"],
}
