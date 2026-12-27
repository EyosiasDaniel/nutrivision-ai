export interface FoodCandidate {
  fdc_id: number
  description: string
  data_type: string
  brand: string | null
}
export interface Nutrients {
  calories_kcal: number | null
  protein_g: number | null
  carbohydrate_g: number | null
  fat_g: number | null
}
export interface FoodSearch { query: string; candidates: FoodCandidate[]; source: string }
export interface Prediction { label: string; confidence: number }
export interface Classification { model: string; predictions: Prediction[]; warning: string }
export interface MealObservation {
  model: string
  observation: {
    status: 'food_detected' | 'no_food_detected' | 'uncertain'
    items: { name: string; visible_ingredients: string[]; possible_ingredients: string[]; uncertainty: string }[]
    limitations: string[]
  }
  warning: string
}
export interface MealItem { fdc_id: number; grams: number }
export interface DraftItem { food: FoodCandidate; grams: string; key: number }
export interface Portion {
  grams: number
  reference: Nutrients & { food: FoodCandidate; basis_grams: number; source: string; source_url: string }
  estimated_nutrients: Nutrients
  missing_nutrients: string[]
}
export interface MealResult {
  portions: Portion[]
  total_grams: number
  totals: Nutrients
  missing_nutrients: string[]
  is_complete: boolean
  disclaimer: string
}
export interface SavedMeal {
  id: string
  label: string
  consumed_at: string
  created_at: string
  updated_at: string
  nutrition: MealResult
}
export interface HistoryPage { meals: SavedMeal[]; limit: number; offset: number; has_more: boolean }
export interface LoggedSummary {
  meal_count: number
  complete_meal_count: number
  known_meal_counts: Record<keyof Nutrients, number>
  recorded_totals: Nutrients
}
export interface Analytics {
  start_date: string
  end_date: string
  timezone: 'UTC'
  days_with_records: number
  summary: LoggedSummary
  days: (LoggedSummary & { date: string })[]
  insights: { code: string; message: string }[]
  disclaimer: string
}
