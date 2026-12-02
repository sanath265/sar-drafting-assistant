// Compare 2-4 systems on one case, side by side, scored against the answer key.
import { GitCompareArrows, Loader2 } from "lucide-react"
import { useEffect, useState, type ReactNode } from "react"

import { Check, Empty } from "@/components/bits"
import { ClaimList } from "@/components/DraftPanel"
import { GoldPanel } from "@/components/GoldPanel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import type { CompareResult } from "@/lib/api"
import { api, pct } from "@/lib/api"
import { cn } from "@/lib/utils"

interface Props { caseId: string; systems: Record<string, string>; focus: string[]; onFocus: (ids: string[]) => void }

export function ComparePanel({ caseId, systems, focus, onFocus }: Props) {
  const all = Object.keys(systems)
  const [picked, setPicked] = useState<string[]>(["B1", "P"])
  const [regenerate, setRegenerate] = useState(false)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<CompareResult[]>([])
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [goldFor, setGoldFor] = useState<string | null>(null)

  useEffect(() => { setResults([]); setErrors({}); setGoldFor(null) }, [caseId])

  const toggle = (s: string, on: boolean) =>
    setPicked((p) => (on ? [...p, s] : p.filter((x) => x !== s)).sort((a, b) => all.indexOf(a) - all.indexOf(b)))
  const allOn = picked.length === all.length

  async function run() {
    setBusy(true); setErrors({})
    try {
      const r = await api.compare(caseId, picked, regenerate)
      setResults(r.results); setErrors(r.errors); setGoldFor(null)
    } catch (e) { setErrors({ request: (e as Error).message }) }
    finally { setBusy(false) }
  }

  const valid = picked.length >= 2 && picked.length <= 4

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Compare systems</CardTitle>
          <CardDescription>
            Pick 2 to 4 systems. Saved drafts are reused, so comparing again costs no API calls; missing ones are generated first.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <Label className="flex items-center gap-2 font-medium">
            <Checkbox checked={allOn} onCheckedChange={(on) => setPicked(on ? [...all] : [])} /> Select all
          </Label>
          {all.map((s) => (
            <Label key={s} className="flex items-center gap-2 font-normal">
              <Checkbox checked={picked.includes(s)} onCheckedChange={(on) => toggle(s, Boolean(on))} />
              <span><b>{s}</b> <span className="text-muted-foreground">{systems[s]}</span></span>
            </Label>
          ))}
          <Label className="flex items-center gap-2 font-normal text-muted-foreground">
            <Checkbox checked={regenerate} onCheckedChange={(on) => setRegenerate(Boolean(on))} /> Regenerate (new API calls)
          </Label>
          <Button onClick={run} disabled={!valid || busy}>
            {busy ? <Loader2 className="animate-spin" /> : <GitCompareArrows />} Compare
          </Button>
          {!valid && <span className="text-sm text-amber-800">Choose 2 to 4 systems.</span>}
          {Object.entries(errors).map(([k, v]) => <div key={k} className="w-full text-sm text-red-700">{k}: {v}</div>)}
        </CardContent>
      </Card>

      {results.length === 0 && !busy && <Empty>Choose systems and click Compare.</Empty>}

      {results.length > 0 && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>Scorecard against the answer key</CardTitle>
              <CardDescription>Automatic checks on development data. A person should confirm a sample of claims before reporting.</CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <ScoreTable results={results} />
            </CardContent>
          </Card>

          <div className={cn("grid gap-4", results.length === 2 ? "lg:grid-cols-2" : results.length === 3 ? "lg:grid-cols-3" : "lg:grid-cols-2 2xl:grid-cols-4")}>
            {results.map((r) => (
              <Card key={r.system} className="min-w-0">
                <CardHeader>
                  <CardTitle className="flex flex-wrap items-center gap-2">
                    {r.system} <span className="text-sm font-normal text-muted-foreground">{systems[r.system]}</span>
                    <Badge variant="outline">{r.source}</Badge>
                  </CardTitle>
                  <CardDescription className="flex flex-wrap items-center gap-2">
                    {r.draft.model || "no LLM"} · v{r.draft.version}
                    <Button size="xs" variant={goldFor === r.system ? "default" : "outline"}
                      onClick={() => setGoldFor(goldFor === r.system ? null : r.system)}>
                      Answer key details
                    </Button>
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {goldFor === r.system
                    ? <GoldPanel cmp={r.comparison} onFocus={onFocus} />
                    : <ClaimList compact claims={r.draft.claims} focus={focus} onSelect={(c) => onFocus(c.evidence_ids)} />}
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function ScoreTable({ results }: { results: CompareResult[] }) {
  const rows: [string, (r: CompareResult) => ReactNode][] = [
    ["Claims", (r) => r.score.material_claims],
    ["Supported by checker", (r) => pct(r.score.supported_rate)],
    ["Flagged unsupported or contradicted", (r) => <Check ok={r.score.unsupported_or_contradicted === 0}>{r.score.unsupported_or_contradicted}</Check>],
    ["Claims with a citation", (r) => pct(r.score.citation_coverage)],
    ["Amounts correct", (r) => pct(r.score.numeric_accuracy)],
    ["Required facts covered", (r) => {
      const f = r.comparison.required_facts
      const n = f.filter((x) => x.found).length
      return <Check ok={n === f.length}>{n}/{f.length}</Check>
    }],
    ["Totals match answer key", (r) => r.comparison.totals.length === 0 ? "n/a"
      : r.score.aggregates_correct == null ? <Check ok={false} warn>no computed totals</Check>
      : <Check ok={r.score.aggregates_correct}>{r.score.aggregates_correct ? "yes" : "no"}</Check>],
    ["Open questions found", (r) => found(r.comparison.open_questions, r.comparison.extra_open_questions.length)],
    ["Conflicts found", (r) => found(r.comparison.conflicts, r.comparison.extra_conflicts.length)],
    ["Forbidden statements made", (r) => {
      const n = r.comparison.forbidden_statements.filter((f) => f.violated).length
      return <Check ok={n === 0}>{n}</Check>
    }],
    ["LLM calls · time", (r) => `${r.draft.llm_calls} · ${r.draft.latency_s}s`],
  ]
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b text-left">
          <th className="px-2 py-2 font-medium text-muted-foreground">Check</th>
          {results.map((r) => <th key={r.system} className="px-2 py-2 font-semibold">{r.system}</th>)}
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, cell]) => (
          <tr key={label} className="border-b last:border-0">
            <td className="px-2 py-1.5 text-muted-foreground">{label}</td>
            {results.map((r) => <td key={r.system} className="px-2 py-1.5 tabular-nums">{cell(r)}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function found(items: { found: boolean }[], extra: number) {
  if (items.length === 0) return extra ? <Check ok={false} warn>{extra} raised, none expected</Check> : "none expected"
  const n = items.filter((i) => i.found).length
  return <Check ok={n === items.length}>{n}/{items.length}{extra ? ` (+${extra} extra)` : ""}</Check>
}
