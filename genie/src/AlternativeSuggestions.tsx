import { ArrowRight, ShieldCheck } from 'lucide-react'
import type { AlternativeResult } from './types'

export default function AlternativeSuggestions({ result, onChoose }: {
  result: AlternativeResult | null
  onChoose: (alternative: AlternativeResult['alternatives'][number]) => void
}) {
  if (!result || result.has_results) return null
  return <section className="alternative-suggestions" aria-label="Search alternatives">
    <div className="alternative-heading"><strong>{result.explanation ?? 'No verified matches were found.'}</strong></div>
    {result.protected_constraints?.length ? <p className="alternative-protected"><ShieldCheck size={13} /> Saved diet and allergen restrictions remain unchanged.</p> : null}
    {result.alternatives?.length ? <div className="alternative-actions">{result.alternatives.map((alternative) => <button type="button" key={alternative.id} onClick={() => onChoose(alternative)}>{alternative.label}<ArrowRight size={13} /></button>)}</div> : <p className="alternative-empty">Try changing a flexible cuisine or spice preference.</p>}
  </section>
}
