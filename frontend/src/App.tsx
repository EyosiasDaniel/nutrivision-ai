import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from './api'
import type { Analytics, Classification, DraftItem, FoodCandidate, HistoryPage, MealObservation, MealResult, Nutrients } from './types'
import { checkDates, checkImage, displayNutrient, mealItems } from './validation'

const nutrientLabels: { key: keyof Nutrients; label: string; unit: string }[] = [
  { key: 'calories_kcal', label: 'Energy', unit: 'kcal' },
  { key: 'protein_g', label: 'Protein', unit: 'g' },
  { key: 'carbohydrate_g', label: 'Carbohydrate', unit: 'g' },
  { key: 'fat_g', label: 'Fat', unit: 'g' },
]

function NutrientGrid({ values }: { values: Nutrients }) {
  return <dl className="nutrients">{nutrientLabels.map(({ key, label, unit }) =>
    <div key={key}><dt>{label}</dt><dd>{displayNutrient(values[key], unit)}</dd></div>,
  )}</dl>
}

function Panel({ id, title, children, subtitle }: { id: string; title: string; children: ReactNode; subtitle?: string }) {
  return <section className="panel" id={id}><h2>{title}</h2>{subtitle && <p className="muted">{subtitle}</p>}{children}</section>
}
const message = (error: unknown) => error instanceof Error ? error.message : 'An unexpected error occurred.'
const utcDate = (offset: number) => {
  const d = new Date()
  d.setUTCDate(d.getUTCDate() + offset)
  return d.toISOString().slice(0, 10)
}

export default function App() {
  const [health, setHealth] = useState('Checking API…')
  const [busy, setBusy] = useState('')
  const pending = useRef(false)
  const [notice, setNotice] = useState<{ text: string; error: boolean } | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState('')
  const [externalConsent, setExternalConsent] = useState(false)
  const [classification, setClassification] = useState<Classification | null>(null)
  const [observation, setObservation] = useState<MealObservation | null>(null)
  const [query, setQuery] = useState('')
  const [candidates, setCandidates] = useState<FoodCandidate[] | null>(null)
  const [draft, setDraft] = useState<DraftItem[]>([])
  const nextKey = useRef(1)
  const [result, setResult] = useState<MealResult | null>(null)
  const [label, setLabel] = useState('Meal')
  const [saveConsent, setSaveConsent] = useState(false)
  const [history, setHistory] = useState<HistoryPage | null>(null)
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [start, setStart] = useState(() => utcDate(-6))
  const [end, setEnd] = useState(() => utcDate(0))

  useEffect(() => {
    let active = true
    api.health().then(r => { if (active) setHealth(r.status === 'healthy' ? 'API connected' : 'API unavailable') })
      .catch(() => { if (active) setHealth('API unavailable') })
    return () => { active = false }
  }, [])
  useEffect(() => {
    if (!file) { setPreview(''); return }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  const run = async (name: string, work: () => Promise<void>) => {
    if (pending.current) return
    pending.current = true
    setBusy(name); setNotice(null)
    try { await work() }
    catch (error) { setNotice({ text: message(error), error: true }) }
    finally { pending.current = false; setBusy('') }
  }
  const locked = busy !== ''
  const invalidate = () => { setResult(null); setSaveConsent(false) }
  const changeFile = (chosen: File | undefined) => {
    setFile(null); setClassification(null); setObservation(null); setExternalConsent(false); setNotice(null)
    if (!chosen) return
    try { checkImage(chosen); setFile(chosen) }
    catch (error) { setNotice({ text: message(error), error: true }) }
  }
  const search = (value: string) => {
    setQuery(value); setCandidates(null)
    void run('Searching food references', async () => {
      if (!value.trim() || value.trim().length > 100) throw new Error('Enter a food name of 1–100 characters.')
      setCandidates((await api.search(value)).candidates)
    })
  }
  const addFood = (food: FoodCandidate) => {
    if (draft.length >= 10) return
    const key = nextKey.current++
    invalidate(); setDraft(rows => [...rows, { food, grams: '', key }])
  }
  const calculate = () => void run('Calculating meal', async () => {
    invalidate(); setResult(await api.calculate(mealItems(draft)))
  })
  const save = () => void run('Saving meal', async () => {
    if (!result) throw new Error('Calculate the current meal first.')
    if (!label.trim() || label.trim().length > 80) throw new Error('Enter a meal label of 1–80 characters.')
    const saved = await api.save(mealItems(draft), label.trim(), saveConsent)
    setSaveConsent(false); setHistory(null); setAnalytics(null)
    setNotice({ text: `Saved "${saved.label}" locally. Reload history to see it.`, error: false })
  })
  const loadHistory = (offset = 0) => void run('Loading history', async () => {
    setHistory(null); setHistory(await api.history(offset))
  })
  const remove = (id: string) => {
    if (!window.confirm('Delete this saved meal from local history?')) return
    void run('Deleting meal', async () => {
      await api.remove(id)
      setHistory(null); setAnalytics(null)
      setNotice({ text: 'Saved meal deleted. Reload history to see the updated list.', error: false })
    })
  }

  return <div className="shell">
    <aside className="sidebar">
      <a className="brand" href="#top"><span className="brand-mark" aria-hidden="true">N</span><span>NutriVision<span className="brand-ai"> AI</span></span></a>
      <nav aria-label="Workspace"><a href="#recognition">Food recognition</a><a href="#meal">Meal builder</a><a href="#history">Saved meals</a><a href="#analytics">Analytics</a></nav>
      <div className="connection"><span className={health === 'API connected' ? 'dot connected' : 'dot'} />{health}</div>
      <p className="sidebar-note">Local workspace · History is opt-in.</p>
    </aside>
    <main id="top">
      <header className="hero"><div><h1>Meal workspace</h1><p>Recognize foods, confirm reference matches, and calculate estimates from measured portions.</p></div><div className="hero-art" aria-hidden="true"><span /><span /><span /></div></header>
      <div className="status" aria-live="polite">{busy && <p className="working">{busy}…</p>}{notice && <p role={notice.error ? 'alert' : 'status'} className={notice.error ? 'alert error' : 'alert'}>{notice.text}</p>}</div>
      <div className="workspace">
        <Panel id="recognition" title="Food recognition" subtitle="A photo is optional. You can build a meal using manual search instead.">
          <div className="upload">
            {preview ? <img src={preview} alt="Selected meal photograph" /> : <div className="upload-empty">Choose a food photo</div>}
            <label htmlFor="photo">JPEG, PNG or WebP · up to 5 MiB</label>
            <input id="photo" type="file" accept="image/jpeg,image/png,image/webp" disabled={locked} onChange={e => changeFile(e.target.files?.[0])} />
          </div>
          <button disabled={!file || locked} onClick={() => void run('Recognizing food', async () => { setClassification(null); setObservation(null); setClassification(await api.classify(file!)) })}>Recognize locally</button>
          <details><summary>Optional external meal analysis</summary><p className="muted">This sends the selected image to the configured external AI provider. Do not upload personal or sensitive images.</p>
          <label className="check"><input type="checkbox" checked={externalConsent} disabled={locked || !file} onChange={e => setExternalConsent(e.target.checked)} /> I consent to external image processing.</label>
          <button className="secondary" disabled={locked || !file || !externalConsent} onClick={() => void run('Analyzing photo externally', async () => { setObservation(null); setClassification(null); setObservation(await api.analyze(file!, externalConsent)); setExternalConsent(false) })}>Analyze externally</button></details>
          {classification && <div className="results"><h3>Possible matches</h3><p className="muted">{classification.warning}</p>{classification.predictions.map(p => <button className="candidate" key={p.label} disabled={locked} onClick={() => search(p.label.replaceAll('_', ' '))}><span>{p.label.replaceAll('_', ' ')}</span><span>{Math.round(p.confidence * 100)}% · Search</span></button>)}</div>}
          {observation && <div className="results"><h3>Image observations</h3><p className="muted">{observation.warning}</p><p>{observation.observation.status.replaceAll('_', ' ')}</p>{observation.observation.items.map((item, i) => <div key={i} className="observation"><button className="candidate" disabled={locked} onClick={() => search(item.name)}>{item.name} · Search</button><p>{item.uncertainty}</p>{item.visible_ingredients.length > 0 && <p>Visible: {item.visible_ingredients.join(', ')}</p>}{item.possible_ingredients.length > 0 && <p>Possible: {item.possible_ingredients.join(', ')}</p>}</div>)}<ul>{observation.observation.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul></div>}
        </Panel>
        <Panel id="meal" title="Meal builder" subtitle="Choose USDA references that match the food and preparation. Enter measured weights, not guesses from the image.">
          <form className="inline" onSubmit={e => { e.preventDefault(); search(query) }}><label className="grow">Search food references<input maxLength={100} value={query} disabled={locked} onChange={e => { setQuery(e.target.value); setCandidates(null) }} placeholder="e.g. cooked lentils" /></label><button disabled={locked || !query.trim()}>Search</button></form>
          {candidates !== null && <div className="results"><h3>Search results</h3>{!candidates.length && <p>No references found.</p>}{candidates.map(food => <button className="candidate" key={food.fdc_id} disabled={locked || draft.length >= 10} onClick={() => addFood(food)}><span>{food.description}<small>{food.data_type} · #{food.fdc_id}</small></span><span>Add +</span></button>)}</div>}
          <h3>Selected foods <span className="muted">({draft.length}/10)</span></h3>
          {!draft.length && <p className="empty">Add a reference to begin.</p>}
          {draft.map(row => <div className="draft-row" key={row.key}><span>{row.food.description}<small>FDC #{row.food.fdc_id}</small></span><label>Grams<input type="number" min="0" max="10000" step="any" value={row.grams} disabled={locked} onChange={e => { invalidate(); setDraft(rows => rows.map(r => r.key === row.key ? { ...r, grams: e.target.value } : r)) }} /></label><button className="secondary" disabled={locked} onClick={() => { invalidate(); setDraft(rows => rows.filter(r => r.key !== row.key)) }} aria-label={'Remove ' + row.food.description}>Remove</button></div>)}
          <button disabled={locked || !draft.length} onClick={calculate}>Calculate estimates</button>
          {result && <div className="results"><h3>Estimated meal nutrients</h3><NutrientGrid values={result.totals} /><p className="muted">{result.disclaimer} Unknown values are not zero.</p>
          <details><summary>Source references and portions</summary>{result.portions.map((portion, i) => <div className="source" key={i}><a href={'https://fdc.nal.usda.gov/food-details/' + portion.reference.food.fdc_id + '/nutrients'} target="_blank" rel="noreferrer">{portion.reference.food.description}</a><small>{portion.grams} g · USDA FoodData Central</small><NutrientGrid values={portion.estimated_nutrients} /></div>)}</details>
          <div className="save"><label>Meal label<input maxLength={80} value={label} disabled={locked} onChange={e => setLabel(e.target.value)} /></label><label className="check"><input type="checkbox" checked={saveConsent} disabled={locked} onChange={e => setSaveConsent(e.target.checked)} /> Save this meal to local history.</label><button className="secondary" disabled={locked || !saveConsent} onClick={save}>Save meal</button></div></div>}
        </Panel>
        <Panel id="history" title="Saved meals" subtitle="Private local SQLite records. History must be enabled in the backend settings.">
          <button className="secondary" disabled={locked} onClick={() => loadHistory()}>Load saved meals</button>
          {history && <div className="results">{history.meals.length === 0 && <p>No saved meals on this page.</p>}{history.meals.map(meal => <article className="history-row" key={meal.id}><div><h3>{meal.label}</h3><small>{new Date(meal.consumed_at).toLocaleString()}</small><p>{meal.nutrition.portions.length} food reference(s)</p></div><details><summary>Details</summary><NutrientGrid values={meal.nutrition.totals} /><ul>{meal.nutrition.portions.map((p, i) => <li key={i}>{p.reference.food.description} · {p.grams} g</li>)}</ul></details><button className="danger" disabled={locked} onClick={() => remove(meal.id)}>Delete</button></article>)}<div className="inline"><button className="secondary" disabled={locked || history.offset === 0} onClick={() => loadHistory(Math.max(0, history.offset - history.limit))}>Previous</button><button className="secondary" disabled={locked || !history.has_more} onClick={() => loadHistory(history.offset + history.limit)}>Next</button></div></div>}
        </Panel>
        <Panel id="analytics" title="Recorded meal summary" subtitle="Review saved records over an inclusive UTC date range. These are not complete intake or dietary targets.">
          <form className="date-form" onSubmit={e => { e.preventDefault(); void run('Loading analytics', async () => { setAnalytics(null); checkDates(start, end); setAnalytics(await api.analytics(start, end)) }) }}><label>Start (UTC)<input type="date" value={start} disabled={locked} onChange={e => { setStart(e.target.value); setAnalytics(null) }} required /></label><label>End (UTC)<input type="date" value={end} disabled={locked} onChange={e => { setEnd(e.target.value); setAnalytics(null) }} required /></label><button disabled={locked}>View summary</button></form>
          {analytics && <div className="results"><div className="summary-stats"><div><strong>{analytics.summary.meal_count}</strong><span>Saved meals</span></div><div><strong>{analytics.days_with_records}</strong><span>Dates with records</span></div><div><strong>{analytics.summary.complete_meal_count}</strong><span>Complete references</span></div></div><NutrientGrid values={analytics.summary.recorded_totals} /><ul className="insights">{analytics.insights.map(insight => <li key={insight.code}>{insight.message}</li>)}</ul><p className="muted">{analytics.disclaimer}</p></div>}
        </Panel>
      </div>
      <footer>NutriVision AI · Source-linked estimates, not medical or dietary advice.</footer>
    </main>
  </div>
}
