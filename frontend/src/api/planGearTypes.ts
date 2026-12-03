// The shapes of the plan gear routes. They mirror `plan_gear_models.py`.

export type PlanGearType = "camera" | "lens" | "mount_adapter" | "other"
export type PlanGearSource = "owned" | "rented" | "borrowed"
// `suggested` is an item Claude proposed that the person has not answered.
export type PlanGearStatus = "suggested" | "accepted" | "removed"

// One item on a plan's kit list. `item_id` is null for an item that is not in
// the gear catalog, such as a rented tripod.
export type PlanGear = {
  plan_gear_id: string
  plan_id: string
  item_id: string | null
  gear_type: PlanGearType
  display_name: string
  gear_source: PlanGearSource
  rental_cost: number | null
  rental_currency: string | null
  plan_gear_status: PlanGearStatus
  created_at: string
}

// How many shots plan one kit item. The Kit tab reads it before a removal,
// because removing the item takes it off those shots.
export type PlanGearUsage = {
  shot_count: number
}

// An item of the person's own gear that can still be put on the plan as owned.
export type OwnedGearChoice = {
  item_id: string
  gear_type: Exclude<PlanGearType, "other">
  display_name: string
}

// What the Add item form sends. An owned item names its `item_id`, and the
// server takes the name and type from the person's gear.
export type NewPlanGear = {
  item_id: string | null
  display_name: string
  gear_type: PlanGearType
  gear_source: PlanGearSource
  rental_cost: number | null
  rental_currency: string | null
}
