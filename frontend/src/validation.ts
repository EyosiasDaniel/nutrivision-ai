import type { DraftItem, MealItem } from './types.ts'

export function mealItems(draft: DraftItem[]): MealItem[] {
  if (draft.length < 1 || draft.length > 10) throw new Error('Select between one and ten food references.')
  return draft.map(row => {
    const grams = Number(row.grams)
    if (!row.grams.trim() || !Number.isFinite(grams) || grams <= 0 || grams > 10000) {
      throw new Error('Enter a measured quantity greater than zero and at most 10,000 grams for each item.')
    }
    if (!Number.isInteger(row.food.fdc_id) || row.food.fdc_id < 1 || row.food.fdc_id > 2147483647) {
      throw new Error('Select a valid USDA food reference.')
    }
    return { fdc_id: row.food.fdc_id, grams }
  })
}

export function checkImage(file: File): void {
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) throw new Error('Choose a JPEG, PNG or WebP image.')
  if (file.size === 0 || file.size > 5 * 1024 * 1024) throw new Error('The image must be nonempty and no larger than 5 MiB.')
}

export function checkDates(start: string, end: string): void {
  const parse = (value: string) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return NaN
    const date = new Date(value + 'T00:00:00Z')
    return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value ? date.getTime() : NaN
  }
  const a = parse(start), b = parse(end)
  if (!Number.isFinite(a) || !Number.isFinite(b) || b < a || b - a >= 31 * 86400000 || end === '9999-12-31') {
    throw new Error('Choose an inclusive UTC date range of 1–31 days.')
  }
}

export const displayNutrient = (value: number | null, unit: string) =>
  value === null ? 'Unknown' : new Intl.NumberFormat('en-CA', { maximumFractionDigits: 2 }).format(value) + ' ' + unit
