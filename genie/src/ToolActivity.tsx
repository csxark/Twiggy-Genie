import { CheckCircle2, LoaderCircle, TriangleAlert, X } from 'lucide-react'

export type ToolActivityItem = {
  name: string
  status: 'running' | 'success' | 'failed'
  summary: string
  duration_ms?: number
  started_at?: string
  completed_at?: string
}

const labels: Record<string, string> = {
  search_restaurants: 'Searching restaurants',
  get_menu: 'Exploring restaurant menu',
  add_to_cart: 'Updating your cart',
  view_cart: 'Checking your cart',
  preview_order: 'Preparing order preview',
  place_order: 'Processing approved order',
  track_order: 'Checking order status',
  cancel_order: 'Processing cancellation',
}

export default function ToolActivity({ tools }: { tools: ToolActivityItem[] }) {
  if (!tools.length) return null
  return <section className="tool-activity" aria-label="Genie MCP activity">
    <span className="tool-activity-label">GENIE ACTIVITY</span>
    {tools.slice(-6).map((tool, index) => <div className={`tool-activity-row ${tool.status}`} key={`${tool.name}-${tool.started_at ?? tool.completed_at ?? index}`}>
      {tool.status === 'running'
        ? <LoaderCircle size={13} className="spin" />
        : tool.status === 'success'
          ? <CheckCircle2 size={13} />
          : <TriangleAlert size={13} />}
      <span>{labels[tool.name] ?? 'Working with Twiggy'}</span>
      {typeof tool.duration_ms === 'number' && <small>{tool.duration_ms >= 1000 ? `${(tool.duration_ms / 1000).toFixed(1)}s` : `${tool.duration_ms}ms`}</small>}
      {tool.status === 'failed' && <button type="button" aria-label="Hide tool activity error"><X size={12} /></button>}
    </div>)}
  </section>
}
