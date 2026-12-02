// Free-form questions answered from case-scoped retrieval.
import { Loader2, Search } from "lucide-react"
import { useEffect, useState } from "react"

import { Check, Empty, IdChip } from "@/components/bits"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import type { AskResult } from "@/lib/api"
import { api } from "@/lib/api"

const PRESETS = [
  "Summarise the transaction activity with totals.",
  "Why was this case reviewed?",
  "What information is missing or still open?",
  "Do any sources contradict each other?",
  "Who are the counterparties?",
]

export function AskPanel({ caseId, focus, onFocus }: { caseId: string; focus: string[]; onFocus: (ids: string[]) => void }) {
  const [q, setQ] = useState("")
  const [k, setK] = useState(6)
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState<AskResult | null>(null)
  const [error, setError] = useState("")

  useEffect(() => { setRes(null); setError("") }, [caseId])

  async function ask(question = q) {
    if (!question.trim()) return
    setQ(question); setBusy(true); setError("")
    try {
      const r = await api.ask(caseId, question, k)
      setRes(r); onFocus(r.answer ? r.cited_ids : r.evidence.map((e) => e.source_id))
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Ask about this case</CardTitle>
          <CardDescription>Answers use only evidence retrieved from the selected case.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. What information is still missing?" rows={2} />
          <div className="flex flex-wrap gap-1.5">
            {PRESETS.map((p) => (
              <Button key={p} size="xs" variant="secondary" onClick={() => ask(p)}>{p}</Button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground">top-k</span>
            <Input type="number" min={1} max={20} value={k} onChange={(e) => setK(Number(e.target.value))} className="w-20" />
            <Button onClick={() => ask()} disabled={busy}>{busy ? <Loader2 className="animate-spin" /> : <Search />} Retrieve and answer</Button>
          </div>
          {error && <div className="text-sm text-red-700">{error}</div>}
        </CardContent>
      </Card>

      {!res && <Empty>No question asked yet.</Empty>}
      {res && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Answer</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              {res.answer ? (
                <>
                  <p className="leading-relaxed whitespace-pre-wrap">{res.answer}</p>
                  <Check ok={res.invalid_citations.length === 0}>
                    {res.invalid_citations.length ? `Citations not in the evidence: ${res.invalid_citations.join(", ")}`
                      : `All ${res.cited_ids.length} cited IDs are in the retrieved evidence.`}
                  </Check>
                  {res.uncited_sentences > 0 && <div><Check ok={false} warn>{res.uncited_sentences} sentence(s) without a citation</Check></div>}
                  <p className="text-xs text-muted-foreground">{res.llm} · {res.latency_s}s · {res.label}</p>
                </>
              ) : <Check ok={false} warn>{res.error}</Check>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Retrieved evidence</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              {res.evidence.map((e) => (
                <div key={e.source_id} className="border-b pb-2 last:border-0">
                  <IdChip id={e.source_id} active={focus.includes(e.source_id)} onClick={() => onFocus([e.source_id])} />{" "}
                  {e.text}
                  <div className="text-xs text-muted-foreground">{e.source_type} · distance {e.distance}</div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
