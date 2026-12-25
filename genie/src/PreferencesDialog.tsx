import { useEffect, useRef, useState } from 'react'
import { LoaderCircle, Save, X } from 'lucide-react'
import { apiUrl } from './api'

type Profile = { user_id: number; email: string; name: string | null; city: string; diet: string; allergens: string[]; default_budget: number | null; delivery_address?: string | null }
const commonAllergens = [{ label: 'Dairy', value: 'dairy' }, { label: 'Gluten', value: 'gluten' }, { label: 'Soy', value: 'soy' }, { label: 'Peanut', value: 'peanut' }, { label: 'Tree nut', value: 'tree_nut' }, { label: 'Egg', value: 'egg' }, { label: 'Shellfish', value: 'shellfish' }]
const allergenKey = (value: string) => value.trim().toLowerCase().replace(/\s+/g, '_').replace(/s$/, '')

export default function PreferencesDialog({ profile, onClose, onSaved }: { profile: Profile; onClose: () => void; onSaved: (profile: Profile) => void }) {
  const [form, setForm] = useState({ name: profile.name ?? '', city: profile.city, diet: profile.diet, allergens: profile.allergens.join(', '), budget: profile.default_budget?.toString() ?? '', address: profile.delivery_address ?? '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const dialogRef = useRef<HTMLDialogElement>(null)
  const closeRef = useRef(onClose)
  useEffect(() => {
    closeRef.current = onClose
  }, [onClose])
  useEffect(() => {
    const dialog = dialogRef.current
    dialog?.showModal()
    return () => { if (dialog?.open) dialog.close() }
  }, [])
  async function save(event: React.FormEvent) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      const response = await fetch(apiUrl('/api/genie/profile'), { method: 'PATCH', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: form.name || null, city: form.city, diet: form.diet, allergens: form.allergens.split(',').map((item) => item.trim()).filter(Boolean), default_budget: form.budget ? Number(form.budget) : null, delivery_address: form.address || null }) })
      const result = await response.json().catch(() => ({}))
      const msg = result?.error?.message ?? result?.detail?.message ?? 'Could not save your preferences.'
      if (response.status === 401) window.dispatchEvent(new CustomEvent('genie:unauthorized', { detail: msg }))
      if (!response.ok) throw new Error(msg)
      onSaved(result as Profile)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not save your preferences.') }
    finally { setBusy(false) }
  }
  function toggleAllergen(value: string, checked: boolean) {
    const items = form.allergens.split(',').map((item) => item.trim()).filter(Boolean)
    const matches = items.filter((item) => allergenKey(item) === value)
    const next = checked ? (matches.length ? items : [...items, value]) : items.filter((item) => allergenKey(item) !== value)
    setForm({ ...form, allergens: next.join(', ') })
  }
  const selectedAllergens = form.allergens.split(',').map(allergenKey)
  return <dialog ref={dialogRef} className="prefs-dialog" aria-labelledby="prefs-title" onCancel={(event) => { event.preventDefault(); closeRef.current() }}>
    <header><div><span className="side-label">YOUR FOOD, YOUR WAY</span><h2 id="prefs-title">Food preferences</h2></div><button className="icon-button" aria-label="Close preferences" onClick={onClose}><X size={18} /></button></header>
    <p className="prefs-copy">Genie uses these details to keep recommendations and cart checks personal.</p>
    <form onSubmit={(event) => void save(event)}>
      <label>Name<input value={form.name} maxLength={120} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
      <label>City<select value={form.city} onChange={(event) => setForm({ ...form, city: event.target.value })}>{['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'].map((city) => <option key={city}>{city}</option>)}</select></label>
      <label>Diet<select value={form.diet} onChange={(event) => setForm({ ...form, diet: event.target.value })}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">No restriction</option></select></label>
      <fieldset className="allergen-fieldset"><legend>Allergen restrictions</legend><div className="allergen-options">{commonAllergens.map((allergen) => <label key={allergen.value}><input type="checkbox" checked={selectedAllergens.includes(allergen.value)} onChange={(event) => toggleAllergen(allergen.value, event.target.checked)} /> {allergen.label}</label>)}</div><label className="custom-allergen-label">Other restrictions<input value={form.allergens} onChange={(event) => setForm({ ...form, allergens: event.target.value })} placeholder="Add comma-separated allergens" /></label></fieldset>
      <label>Budget per order<input type="number" min="1" step="1" value={form.budget} onChange={(event) => setForm({ ...form, budget: event.target.value })} placeholder="Optional" /></label>
      <label>Delivery address<input value={form.address} maxLength={1000} onChange={(event) => setForm({ ...form, address: event.target.value })} placeholder="Add a delivery address" /></label>
      {error && <p className="error-text" role="alert">{error}</p>}
      <div className="prefs-actions"><button type="button" className="prefs-cancel" onClick={onClose}>Cancel</button><button className="primary-button" disabled={busy}>{busy ? <LoaderCircle size={15} className="spin" /> : <Save size={15} />} Save preferences</button></div>
    </form>
  </dialog>
}
