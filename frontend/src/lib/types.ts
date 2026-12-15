export type Rating = "good" | "neutral" | "caution" | "avoid";
export type Light = "green" | "amber" | "red";

export interface User {
  id: string;
  email: string;
  full_name: string;
  age: number | null;
  gender: string | null;
  location: string | null;
  created_at: string;
}

export interface Health {
  allergies: string[];
  diet: string;
  conditions: string[];
  avoid_ingredients: string[];
}

export interface Ingredient {
  name: string;
  plain_name: string;
  e_number: string | null;
  category: string;
  rating: Rating;
  reason: string;
  is_additive: boolean;
  ultra_processed_marker: boolean;
  allergens: string[];
  percentage: number | null;
}

export interface Alert {
  severity: "danger" | "warning" | "info";
  title: string;
  detail: string;
}

export interface TrafficLight {
  key: string;
  label: string;
  value: number;
  unit: string;
  light: Light;
}

export interface Nutrition {
  basis: string;
  is_beverage: boolean;
  serving_size_g: number | null;
  energy_kcal: number | null;
  fat_g: number | null;
  saturated_fat_g: number | null;
  trans_fat_g: number | null;
  carbohydrate_g: number | null;
  sugars_g: number | null;
  added_sugars_g: number | null;
  fiber_g: number | null;
  protein_g: number | null;
  salt_g: number | null;
  sodium_mg: number | null;
}

export interface ScanDetail {
  id: string;
  source: "image" | "text";
  product_name: string | null;
  brand: string | null;
  saved: boolean;
  created_at: string;
  has_image: boolean;
  ai_model: string;
  score: number;
  band: string;
  score_breakdown: { label: string; points: number }[];
  nova_group: number | null;
  summary: string;
  positives: string[];
  concerns: string[];
  recommendations: string[];
  healthier_alternatives: string[];
  ingredients: Ingredient[];
  ingredients_text: string;
  additives: Ingredient[];
  allergens: string[];
  may_contain: string[];
  allergen_statements: string[];
  nutrition: Nutrition | null;
  nutrition_per_100: Nutrition | null;
  traffic_lights: TrafficLight[];
  personal_alerts: Alert[];
  profile_set: boolean;
}

export interface ScanSummary {
  id: string;
  product_name: string | null;
  brand: string | null;
  source: string;
  score: number;
  band: string;
  nova_group: number | null;
  saved: boolean;
  has_image: boolean;
  alert_count: number;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  pending?: boolean;
}

export interface Meta {
  allergens: { code: string; label: string }[];
  diets: { code: string; label: string }[];
  conditions: { code: string; label: string }[];
}

export interface Stats {
  total: number;
  average_score: number | null;
  bands: Record<string, number>;
  nova: Record<string, number>;
  trend: { id: string; name: string; score: number; date: string }[];
  top_flagged: { name: string; count: number }[];
  danger_alerts: number;
  best: { id: string; name: string; score: number } | null;
  worst: { id: string; name: string; score: number } | null;
}
