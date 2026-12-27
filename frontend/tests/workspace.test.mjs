import { test, mock } from 'node:test'
import assert from 'node:assert/strict'
import { mealItems, displayNutrient, checkDates, checkImage } from '../src/validation.ts'
import { api, ApiError } from '../src/api.ts'

const food = { fdc_id: 123, description: 'Synthetic food', data_type: 'Foundation', brand: null }
const row = grams => ({ food, grams, key: 1 })

test('meal payload contains only the selected ID and measured grams', () => {
  assert.deepEqual(mealItems([row('125.5')]), [{ fdc_id: 123, grams: 125.5 }])
})
test('invalid quantities and excessive rows are rejected', () => {
  for (const grams of ['', '0', '-3', 'Infinity', 'NaN', '10001']) assert.throws(() => mealItems([row(grams)]))
  assert.throws(() => mealItems([]))
  assert.throws(() => mealItems(Array(11).fill(row('100'))))
  assert.throws(() => mealItems([{ ...row('100'), food: { ...food, fdc_id: -1 } }]))
})
test('unknown and known zero are displayed differently', () => {
  assert.equal(displayNutrient(null, 'g'), 'Unknown')
  assert.equal(displayNutrient(0, 'g'), '0 g')
})
test('date range is inclusive and bounded', () => {
  checkDates('2026-12-01', '2026-12-31')
  checkDates('2026-12-01', '2026-12-01')
  for (const [a,b] of [['2026-12-01','2027-01-01'], ['2026-12-02','2026-12-01'], ['2026-02-30','2026-03-01'], ['','2026-12-01']]) assert.throws(() => checkDates(a,b))
})
test('photo validation rejects unknown types and large files', () => {
  checkImage(new File(['x'], 'synthetic.png', { type: 'image/png' }))
  assert.throws(() => checkImage(new File(['x'], 'x.txt', { type: 'text/plain' })))
  assert.throws(() => checkImage(new File([], 'x.png', { type: 'image/png' })))
  assert.throws(() => checkImage(new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'x.jpg', { type: 'image/jpeg' })))
})
test('external upload and local save require separate explicit consent', () => {
  const spy = mock.method(globalThis, 'fetch', async () => new Response('{}'))
  try {
    assert.throws(() => api.analyze(new File(['x'], 'x.png'), false))
    assert.throws(() => api.save([{ fdc_id: 123, grams: 100 }], 'Meal', false))
    assert.equal(spy.mock.callCount(), 0)
  } finally { spy.mock.restore() }
})
test('local classification and consented external vision submit proper multipart fields', async () => {
  const spy = mock.method(globalThis, 'fetch', async () => new Response('{}'))
  try {
    const file = new File(['x'], 'x.png', { type: 'image/png' })
    await api.classify(file)
    await api.analyze(file, true)
    const [local, external] = spy.mock.calls.map(c => c.arguments)
    assert.equal(local[0], '/api/v1/foods/classify?top_k=5')
    assert.equal(local[1].body.get('file').name, 'x.png')
    assert.equal(local[1].body.has('consent_to_external_processing'), false)
    assert.equal(external[0], '/api/v1/foods/analyze')
    assert.equal(external[1].body.get('consent_to_external_processing'), 'true')
  } finally { spy.mock.restore() }
})
test('calculation and saving use server contracts without passing estimates', async () => {
  const spy = mock.method(globalThis, 'fetch', async () => new Response('{}'))
  try {
    const items = [{ fdc_id: 123, grams: 100 }]
    await api.calculate(items); await api.save(items, 'Lunch', true)
    const [calc, save] = spy.mock.calls.map(c => c.arguments)
    assert.equal(calc[0], '/api/v1/nutrition/meal')
    assert.deepEqual(JSON.parse(calc[1].body), { items })
    assert.equal(save[0], '/api/v1/history/meals')
    assert.deepEqual(JSON.parse(save[1].body), { items, label: 'Lunch', save_to_history: true })
    assert.equal(save[1].cache, 'no-store')
  } finally { spy.mock.restore() }
})
test('queries are encoded and delete handles an empty response', async () => {
  const spy = mock.method(globalThis, 'fetch', async (url) => url.includes('/history/meals/id') ? new Response(null, { status: 204 }) : new Response('{}'))
  try {
    await api.search('rice & beans'); await api.history(10); await api.analytics('2026-12-01','2026-12-07'); await api.remove('id')
    const calls = spy.mock.calls.map(c => c.arguments)
    assert.match(calls[0][0], /q=rice\+%26\+beans/)
    assert.match(calls[1][0], /offset=10/)
    assert.match(calls[2][0], /start_date=2026-12-01&end_date=2026-12-07/)
    assert.equal(calls[3][1].method, 'DELETE')
  } finally { spy.mock.restore() }
})
test('API errors are surfaced without a success response', async () => {
  const spy = mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({ detail: 'Local meal history is disabled.' }), { status: 503 }))
  try { await assert.rejects(api.history(), e => e instanceof ApiError && e.status === 503 && e.message.includes('disabled')) }
  finally { spy.mock.restore() }
})
