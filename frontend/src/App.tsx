import { FileSearch, ShieldCheck } from "lucide-react"
import { useEffect, useMemo, useState } from "react"

import { AskPanel } from "@/components/AskPanel"
import { IdChip, SectionLabel, Timeline } from "@/components/bits"
import { ComparePanel } from "@/components/ComparePanel"
import { DraftPanel } from "@/components/DraftPanel"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { CaseDetail, CaseSummary } from "@/lib/api"
import { api, money } from "@/lib/api"
import { cn } from "@/lib/utils"

export default function App() {
  const [status, setStatus] = useState<{ llm_configured: boolean; provider: string; model: string } | null>(null)
  const [systems, setSystems] = useState<Record<string, string>>({})
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [caseId, setCaseId] = useState("")
  const [detail, setDetail] = useState<CaseDetail | null>(null)
  const [focus, setFocus] = useState<string[]>([])
  const [error, setError] = useState("")

  useEffect(() => {
    Promise.all([api.status(), api.systems(), api.cases()])
      .then(([s, sys, cs]) => { setStatus(s); setSystems(sys); setCases(cs); setCaseId(cs[0]?.case_id ?? "") })
      .catch((e) => setError(`Cannot reach the backend: ${e.message}. Is scripts/serve.py running?`))
  }, [])

  useEffect(() => {
    if (!caseId) return
    setDetail(null); setFocus([])
    api.caseDetail(caseId).then(setDetail).catch((e) => setError(e.message))
  }, [caseId])

  const meta = useMemo(() => cases.find((c) => c.case_id === caseId), [cases, caseId])
  const caseItems = cases.map((c) => ({ value: c.case_id, label: `${c.case_id} · ${c.title}` }))

  return (
    <div className="min-h-screen bg-muted/30">
      <header className="sticky top-0 z-20 border-b bg-background/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-3 px-6 py-3">
          <div className="flex items-center gap-2">
            <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <FileSearch className="size-4" />
            </div>
            <div>
              <div className="leading-tight font-semibold">Explainable SAR Drafting Assistant</div>
              <div className="text-xs text-muted-foreground">Evidence-grounded narrative drafts for human review</div>
            </div>
          </div>
          <Badge variant="outline" className="ml-2 border-amber-300 bg-amber-50 text-amber-800">
            <ShieldCheck /> Synthetic data · human-review draft, not a filing or determination of wrongdoing
          </Badge>
          <div className="ml-auto text-xs text-muted-foreground">
            {status && (status.llm_configured ? <>LLM <b className="text-foreground">{status.provider}</b> · {status.model}</>
              : "No LLM configured: template (B0) and retrieval only")}
          </div>
        </div>
      </header>

      {error && <div className="mx-auto max-w-[1600px] px-6 pt-4 text-sm text-red-700">{error}</div>}

      <main className="mx-auto grid max-w-[1600px] gap-5 px-6 py-5 lg:grid-cols-[360px_1fr]">
        <aside className="space-y-4 lg:sticky lg:top-[72px] lg:h-[calc(100vh-92px)]">
          <Card>
            <CardHeader><CardTitle>Case</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              <Select items={caseItems} value={caseId || null} onValueChange={(v) => v && setCaseId(v as string)}>
                <SelectTrigger className="w-full"><SelectValue placeholder="Loading cases…" /></SelectTrigger>
                <SelectContent>{caseItems.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
              </Select>
              {meta && <div className="text-xs text-muted-foreground">Stratum: {meta.stratum.replaceAll("_", " ")}</div>}
            </CardContent>
          </Card>

          <Card className="lg:max-h-[calc(100%-120px)]">
            <CardContent className="h-full">
              <ScrollArea className="h-full lg:max-h-[calc(100vh-290px)] pr-3">
                {detail && (
                  <div className="space-y-4 text-sm">
                    <div>
                      <SectionLabel>Deterministic totals</SectionLabel>
                      {detail.calculations.length === 0 && <div className="text-muted-foreground">No completed activity.</div>}
                      {detail.calculations.map((c) => (
                        <div key={c.calculation_id} className="flex items-center justify-between py-0.5">
                          <span><IdChip id={c.calculation_id} active={focus.includes(c.calculation_id)} /> {c.direction === "in" ? "Incoming" : "Outgoing"}</span>
                          <span className="font-medium tabular-nums">{money(c.currency, c.amount)}</span>
                        </div>
                      ))}
                    </div>
                    <Separator />
                    <div>
                      <SectionLabel>Gaps, conflicts and flags</SectionLabel>
                      {detail.review_items.length === 0 && <div className="text-muted-foreground">None detected.</div>}
                      {detail.review_items.map((r) => (
                        <button key={r.item_id} type="button" onClick={() => setFocus(r.evidence_ids)}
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
                      <SectionLabel>Case evidence</SectionLabel>
                      {detail.evidence.map((e) => (
                        <div key={e.source_id}
                          className={cn("mb-1 rounded-md p-2 transition-colors", focus.includes(e.source_id) ? "bg-amber-100" : "hover:bg-muted/50")}>
                          <IdChip id={e.source_id} active={focus.includes(e.source_id)} onClick={() => setFocus([e.source_id])} />{" "}
                          <span>{e.text}</span>
                          <div className="text-xs text-muted-foreground">{e.source_type}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </ScrollArea>
            </CardContent>
          </Card>
        </aside>

        <section className="min-w-0 space-y-4">
          {caseId && (
            <Tabs defaultValue="draft">
              <TabsList>
                <TabsTrigger value="draft">Draft &amp; review</TabsTrigger>
                <TabsTrigger value="compare">Compare systems</TabsTrigger>
                <TabsTrigger value="ask">Ask</TabsTrigger>
              </TabsList>
              <TabsContent value="draft" className="mt-4">
                <DraftPanel caseId={caseId} systems={systems} focus={focus} onFocus={setFocus} />
              </TabsContent>
              <TabsContent value="compare" className="mt-4">
                <ComparePanel caseId={caseId} systems={systems} focus={focus} onFocus={setFocus} />
              </TabsContent>
              <TabsContent value="ask" className="mt-4">
                <AskPanel caseId={caseId} focus={focus} onFocus={setFocus} />
              </TabsContent>
            </Tabs>
          )}
          {detail && (
            <Card>
              <CardHeader><CardTitle>Timeline</CardTitle></CardHeader>
              <CardContent><Timeline rows={detail.timeline} /></CardContent>
            </Card>
          )}
        </section>
      </main>
    </div>
  )
}
