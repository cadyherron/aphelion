import type { Category } from "./api";

export const tonnes = (kg: number) => `${(kg / 1000).toFixed(1)} t`;

/** Small quantities with 2 significant figures: 0.0042, 0.31, 1.2, 15 */
export function small(n: number): string {
  if (n === 0) return "0";
  if (n >= 10) return Math.round(n).toLocaleString();
  return Number(n.toPrecision(2)).toString();
}
export const CATEGORY_LABEL: Record<Category, string> = {
  electricity: "Electricity",
  heating: "Heating",
  driving: "Driving",
  flights: "Flights",
  diet: "Food",
};

const FIELD_LABEL: Record<string, string> = {
  region: "region",
  household_size: "household size",
  electricity_kwh_per_month: "electricity use",
  heating_fuel: "heating",
  heating_units_per_month: "heating use",
  vehicle: "vehicle",
  miles_per_day: "miles per day",
  short_haul_flights: "short flights",
  long_haul_flights: "long flights",
  diet: "diet",
};

const VALUE_LABEL: Record<string, string> = {
  ev: "an EV",
  hybrid: "a hybrid",
  gas_car: "a gas car",
  gas_truck: "a pickup / SUV",
  none: "none",
  heavy_meat: "meat most meals",
  average: "some meat",
  vegetarian: "vegetarian",
  vegan: "vegan",
  natural_gas: "natural gas",
  heating_oil: "heating oil",
  propane: "propane",
  electric: "electric / heat pump",
};

/** "vehicle → an EV, miles per day → 20" */
export function describeChange(argsJson: string): string {
  try {
    const args = JSON.parse(argsJson) as Record<string, unknown>;
    const change = (args.change as Record<string, unknown> | undefined) ?? args;
    return Object.entries(change)
      .map(([k, v]) => `${FIELD_LABEL[k] ?? k} → ${VALUE_LABEL[String(v)] ?? String(v)}`)
      .join(", ");
  } catch {
    return "a change";
  }
}
