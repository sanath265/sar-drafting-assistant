// Left-hand case panel: totals, detected flags and every evidence record.
// Scrolling is handled by the parent <aside> (overflow-y-auto, full height).
import { useEffect, useRef } from "react"

import { IdChip, SectionLabel } from "@/components/bits"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import type { CaseDetail } from "@/lib/api"
import { money } from "@/lib/api"
import { cn } from "@/lib/utils"

export function CasePanel({ detail, focus, onFocus }: {
  detail: CaseDetail | null; focus: string[]; onFocus: (ids: string[]) => void
}) {
  const root = useRef<HTMLDivElement>(null)

  // Bring the first highlighted evidence record into view.
  useEffect(() => {
    if (!focus.length || !root.current?.getClientRects().length) return
    root.current.querySelector(`[data-sid="${CSS.escape(focus[0])}"]`)?.scrollIntoView({ block: "nearest" })
  }, [focus])

  if (!detail) return <div className="p-4 text-sm text-muted-foreground">Loading case…</div>
  return (
    <div ref={root} className="space-y-4 p-4 text-sm">
      <div>
        <SectionLabel>Completed activity by currency</SectionLabel>
        {detail.calculations.length === 0 && <div className="text-muted-foreground">No completed activity.</div>}
        {detail.calculations.map((c) => (
          <div key={c.calculation_id} data-sid={c.calculation_id}
            className={cn("flex items-center justify-between rounded-md px-1 py-1", focus.includes(c.calculation_id) && "bg-amber-100")}>
            <span><IdChip id={c.calculation_id} active={focus.includes(c.calculation_id)}
              onClick={() => onFocus([c.calculation_id, ...c.transaction_ids])} /> {c.direction === "in" ? "Incoming" : "Outgoing"}</span>
            <span className="font-medium tabular-nums">{money(c.currency, c.amount)}</span>
          </div>
        ))}
      </div>
      <Separator />
      <div>
        <SectionLabel>Open questions and conflicts</SectionLabel>
        {detail.review_items.length === 0 && <div className="text-muted-foreground">None detected.</div>}
        {detail.review_items.map((r) => (
          <button key={r.item_id} type="button" onClick={() => onFocus(r.evidence_ids)}
            className="mb-1.5 block w-full rounded-md border p-2 text-left hover:bg-muted/50">
            <div className="flex items-center gap-1.5">
              <span className="font-mono text-[11px]">{r.item_id}</span>
              <Badge variant={r.kind === "gap" ? "secondary" : "outline"}>{r.kind}</Badge>
            </div>
            <div className="mt-1">{r.question}</div>
          </button>
        ))}
      </div>
      <Separator />
      <div>
        <SectionLabel>Case evidence ({detail.evidence.length})</SectionLabel>
        {detail.evidence.map((e) => (
          <div key={e.source_id} data-sid={e.source_id}
            className={cn("mb-1 rounded-md p-2 transition-colors", focus.includes(e.source_id) ? "bg-amber-100" : "hover:bg-muted/50")}>
            <IdChip id={e.source_id} active={focus.includes(e.source_id)} onClick={() => onFocus([e.source_id])} />{" "}
            <span>{e.text}</span>
            {e.source_type === "observation" && e.meta?.evidence_ids && (
              <div className="mt-1 flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
                Supporting records
                {e.meta.evidence_ids.split(", ").map((id) => (
                  <IdChip key={id} id={id} active={focus.includes(id)} onClick={() => onFocus([id])} />
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
