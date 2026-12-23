export type Profile = { user_id: number; email: string; name: string | null; city: string; diet: string; allergens: string[]; default_budget: number | null; delivery_address?: string | null }
export type CartLine = { id: number; dish_id: string; name: string; quantity: number; unit_price: number; subtotal: number }
export type Cart = { id?: number; restaurant?: { id?: string; name?: string; is_open?: boolean } | null; items: CartLine[]; item_subtotal: number; delivery_fee: number; total: number; eta?: { eta_minutes?: number } | null }
export type MatchingDish = { id: string; name: string; price: number | string; veg_type: string; jain_friendly: boolean; allergens: string[]; prep_minutes: number; spice_level?: number; rating?: number }
export type PendingOrder = { total: number; items: CartLine[]; restaurant?: { name?: string }; delivery_address?: string; special_instructions?: string | null; eta?: { eta_minutes?: number }; expires_at?: string; requires_additional_approval: boolean; initial_approved: boolean; additional_approved: boolean }
export type Order = { id: number; status: string; restaurant_id?: string; restaurant?: { name?: string }; item_subtotal?: number; delivery_fee?: number; total: number; delivery_address?: string | null; eta_minutes?: number | null; created_at: string; items: { dish_id: string; name: string; quantity: number; unit_price: number; subtotal: number }[]; events?: { status: string; created_at: string; details?: string | null }[] }

export type RecommendationReason = { code: string; label: string; verified: boolean }
export type RestaurantComparison = {
  restaurant_id: string
  name: string
  cuisine?: string
  rating?: number
  estimated_eta?: number
  lowest_eligible_dish_price?: number | string
  eligible_dish_count?: number
  open?: boolean
}
export type SearchAlternative = {
  id: string
  label: string
  type: string
  proposed_value?: string | number
}
export type AlternativeResult = {
  has_results: boolean
  reason_code?: string
  explanation?: string
  protected_constraints?: string[]
  alternatives: SearchAlternative[]
}
