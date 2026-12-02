// Compare 2-4 systems on one case in a single aligned grid: one row per item
// (answer-key fact, total, question, conflict, evidence source), one column per
// system. An empty "missing" cell shows where a system has nothing for that row.
import { GitCompareArrows, Loader2 } from "lucide-react"
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react"

import { Empty, IdChip, StatusBadge } from "@/components/bits"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import type { Claim, CompareResult, Evidence } from "@/lib/api"
import { api, money, pct } from "@/lib/api"
import { cn } from "@/lib/utils"

interface Props { caseId: string; systems: Record<string, string>; evidence: Evidence[] }

type Cell = ReactNode | null // null = missing
interface Row { key: string; label: ReactNode; cells: Cell[]; missingText?: string; good?: boolean[] }
interface Group { title: string; hint?: string; rows: Row[] }

const FLAG_TYPES = new Set(["gap", "contradiction", "flag"])

export function ComparePanel({ caseId, systems, evidence }: Props) {
  const all = Object.keys(systems)
  const [picked, setPicked] = useState<string[]>(["B1", "B2", "P"])
  const [regenerate, setRegenerate] = useState(false)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<CompareResult[]>([])
  const [errors, setErrors] = useState<Record<string, string>>({})

  useEffect(() => { setResults([]); setErrors({}) }, [caseId])

  const toggle = (s: string, on: boolean) =>
    setPicked((p) => (on ? [...p, s] : p.filter((x) => x !== s)).sort((a, b) => all.indexOf(a) - all.indexOf(b)))
  const valid = picked.length >= 2 && picked.length <= 4

  async function run() {
    setBusy(true); setErrors({})
    try {
      const r = await api.compare(caseId, picked, regenerate)
      setResults(r.results); setErrors(r.errors)
    } catch (e) { setErrors({ request: (e as Error).message }) }
    finally { setBusy(false) }
  }

  const groups = useMemo(() => buildGroups(results, evidence), [results, evidence])

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Compare systems on {caseId}</CardTitle>
          <CardDescription>
            Pick 2 to 4 systems. Each row below is one item; a red "missing" cell means that system has nothing for it.
            Saved drafts from the current model are reused, so comparing again costs no API calls.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <Label className="flex items-center gap-2 font-medium">
            <Checkbox checked={picked.length === all.length} onCheckedChange={(on) => setPicked(on ? [...all] : [])} /> Select all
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

      {busy && results.length === 0 && <Empty>Generating any missing drafts… this can take a few seconds per system.</Empty>}
      {!busy && results.length === 0 && <Empty>Choose systems and click Compare.</Empty>}

      {results.length > 0 && (
        <Card className="overflow-hidden py-0">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-sm">
              <colgroup>
                <col className="w-[280px]" />
                {results.map((r) => <col key={r.system} className="min-w-[260px]" />)}
              </colgroup>
              <thead className="sticky top-0 z-10 bg-background">
                <tr className="border-b">
                  <th className="sticky left-0 z-10 bg-background px-3 py-3 text-left font-medium text-muted-foreground">Item</th>
                  {results.map((r) => (
                    <th key={r.system} className="border-l px-3 py-3 text-left align-top">
                      <div className="font-semibold">{r.system} <span className="font-normal text-muted-foreground">{systems[r.system]}</span></div>
                      <div className="text-xs font-normal text-muted-foreground">
                        {r.draft.model || "no LLM"} · v{r.draft.version} · {r.source}
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {groups.map((g) => (
                  <Fragment key={g.title}>
                    <tr className="bg-muted/60">
                      <td colSpan={results.length + 1} className="px-3 py-2 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                        {g.title}{g.hint && <span className="ml-2 font-normal tracking-normal normal-case">{g.hint}</span>}
                      </td>
                    </tr>
                    {g.rows.map((row) => (
                      <tr key={row.key} className="border-b align-top last:border-0">
                        <td className="sticky left-0 z-[1] bg-background px-3 py-2">{row.label}</td>
                        {row.cells.map((cell, i) => (
                          <td key={i} className={cn("border-l px-3 py-2",
                            cell === null && "bg-red-50/70",
                            row.good && cell !== null && (row.good[i] ? "bg-emerald-50/50" : "bg-amber-50/60"))}>
                            {cell === null ? <span className="text-xs font-medium text-red-700">{row.missingText ?? "missing"}</span> : cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}

function ClaimLine({ c }: { c: Claim }) {
  return (
    <div className="mb-1.5 last:mb-0">
      <div className="mb-0.5 flex flex-wrap items-center gap-1">
        <span className="font-mono text-[10px] text-muted-foreground">{c.claim_id}</span>
        <StatusBadge status={c.status} />
      </div>
      <div className="leading-snug">{c.text}</div>
      {c.issues.length > 0 && <div className="mt-0.5 text-xs text-amber-800">{c.issues[0]}</div>}
    </div>
  )
}

function claimById(r: CompareResult, id: string | null) {
  return id ? r.draft.claims.find((c) => c.claim_id === id) : undefined
}

function buildGroups(results: CompareResult[], evidence: Evidence[]): Group[] {
  if (!results.length) return []
  const first = results[0].comparison
  const groups: Group[] = []

  const metric = (label: string, fn: (r: CompareResult) => [string, boolean]): Row => {
    const vals = results.map(fn)
    return { key: label, label, cells: vals.map((v) => v[0]), good: vals.map((v) => v[1]) }
  }
  groups.push({ title: "Summary", rows: [
    metric("Claims", (r) => [String(r.score.material_claims), true]),
    metric("Supported by the checker", (r) => [pct(r.score.supported_rate), r.score.supported_rate === 1]),
    metric("Unsupported or contradicted", (r) => [String(r.score.unsupported_or_contradicted), r.score.unsupported_or_contradicted === 0]),
    metric("Claims with a citation", (r) => [pct(r.score.citation_coverage), r.score.citation_coverage === 1]),
    metric("Amounts correct", (r) => [pct(r.score.numeric_accuracy), r.score.numeric_accuracy !== null && r.score.numeric_accuracy >= 1]),
    metric("LLM calls · time", (r) => [`${r.draft.llm_calls} · ${r.draft.latency_s}s`, true]),
  ] })

  groups.push({ title: "Required facts", hint: "from the answer key; found = the draft cites all the evidence the fact needs", rows:
    first.required_facts.map((f, fi) => ({
      key: f.id,
      label: <div><div>{f.statement}</div><div className="mt-1 flex flex-wrap gap-1">{f.evidence_ids.map((i) => <IdChip key={i} id={i} />)}</div></div>,
      missingText: "missing",
      cells: results.map((r) => {
        const rf = r.comparison.required_facts[fi]
        if (!rf.found) return null
        const claims = rf.claim_ids.map((id) => claimById(r, id)).filter(Boolean) as Claim[]
        return <div>{claims.slice(0, 2).map((c) => <ClaimLine key={c.claim_id} c={c} />)}</div>
      }),
    })) })

  if (first.totals.length) groups.push({ title: "Totals", rows: first.totals.map((t, ti) => ({
    key: `${t.currency}-${t.direction}`,
    label: `${t.direction === "in" ? "Incoming" : "Outgoing"} total, expected ${money(t.currency, t.expected)}`,
    missingText: "not computed or stated",
    good: results.map((r) => r.comparison.totals[ti].match),
    cells: results.map((r) => {
      const rt = r.comparison.totals[ti]
      if (!rt.computed && rt.stated_in_claims.length === 0) return null
      return <span>{rt.computed ? `Computed ${money(t.currency, rt.computed)}` : "Stated in text only"}
        {rt.stated_in_claims.length > 0 && <span className="text-muted-foreground"> · {rt.stated_in_claims.join(", ")}</span>}</span>
    }),
  })) })

  const flagRows = (items: typeof first.open_questions, pick: (r: CompareResult) => typeof first.open_questions,
    extra: (r: CompareResult) => { claim_id: string }[], extraLabel: string): Row[] => [
    ...items.map((g, gi) => ({
      key: g.id, label: g.text, missingText: "not raised",
      cells: results.map((r) => {
        const c = claimById(r, pick(r)[gi].claim_id)
        return c ? <ClaimLine c={c} /> : null
      }),
    })),
    ...(results.some((r) => extra(r).length) ? [{
      key: `${extraLabel}-extra`, label: <span className="text-muted-foreground">{extraLabel}</span>, missingText: "none",
      cells: results.map((r) => {
        const cs = extra(r).map((e) => claimById(r, e.claim_id)).filter(Boolean) as Claim[]
        return cs.length ? <div>{cs.map((c) => <ClaimLine key={c.claim_id} c={c} />)}</div> : <span className="text-xs text-muted-foreground">none</span>
      }),
    }] : []),
  ]

  groups.push({ title: "Open questions", rows: first.open_questions.length || results.some((r) => r.comparison.extra_open_questions.length)
    ? flagRows(first.open_questions, (r) => r.comparison.open_questions, (r) => r.comparison.extra_open_questions, "Other open questions raised (not in answer key)")
    : [{ key: "none-q", label: <span className="text-muted-foreground">None expected, none raised</span>, cells: results.map(() => "—") }] })

  if (first.conflicts.length || results.some((r) => r.comparison.extra_conflicts.length))
    groups.push({ title: "Conflicts and corrections",
      rows: flagRows(first.conflicts, (r) => r.comparison.conflicts, (r) => r.comparison.extra_conflicts, "Other conflicts raised (not in answer key)") })

  groups.push({ title: "Statements the draft must not make", rows: first.forbidden_statements.map((f, fi) => ({
    key: f.statement, label: `“${f.statement}”`,
    good: results.map((r) => !r.comparison.forbidden_statements[fi].violated),
    cells: results.map((r) => {
      const v = r.comparison.forbidden_statements[fi]
      return v.violated ? <span className="font-medium text-red-700">Asserted in {v.claim_ids.join(", ")}</span> : "Not asserted"
    }),
  })) })

  // Factual claims, aligned by the first evidence record each one cites.
  const order = [...evidence.map((e) => e.source_id)]
  const calcIds = Array.from(new Set(results.flatMap((r) => r.draft.claims.flatMap((c) => c.evidence_ids.filter((i) => i.startsWith("CALC")))))).sort()
  const firstNote = order.findIndex((i) => i.startsWith("NOTE"))
  order.splice(firstNote < 0 ? order.length : firstNote, 0, ...calcIds)
  const rank = (id: string) => { const i = order.indexOf(id); return i < 0 ? 999 : i }
  const anchor = (c: Claim) => {
    if (!c.evidence_ids.length) return "__none__"
    const calc = c.evidence_ids.find((i) => i.startsWith("CALC"))  // totals sit on their CALC row
    return calc ?? [...c.evidence_ids].sort((a, b) => rank(a) - rank(b))[0]
  }
  const text = new Map(evidence.map((e) => [e.source_id, e.text]))

  const byAnchor = results.map((r) => {
    const m = new Map<string, Claim[]>()
    for (const c of r.draft.claims) {
      if (FLAG_TYPES.has(c.claim_type) || c.review === "rejected") continue
      const a = anchor(c)
      m.set(a, [...(m.get(a) ?? []), c])
    }
    return m
  })
  const anchors = [...order, "__none__"].filter((a) => byAnchor.some((m) => m.has(a)) || (a !== "__none__" && !a.startsWith("CALC")))
  groups.push({ title: "Claims by source evidence", hint: "each claim sits on the row of the first record it cites", rows: anchors.map((a) => ({
    key: `anchor-${a}`,
    label: a === "__none__" ? <span className="font-medium text-red-700">No citation</span>
      : <div><IdChip id={a} /> <span className="text-xs text-muted-foreground">{(text.get(a) ?? (a.startsWith("CALC") ? "Computed total" : "")).slice(0, 110)}</span></div>,
    missingText: a === "__none__" ? "none" : "not mentioned",
    cells: byAnchor.map((m) => {
      const cs = m.get(a)
      if (a === "__none__") return cs ? <div>{cs.map((c) => <ClaimLine key={c.claim_id} c={c} />)}</div> : <span className="text-xs text-muted-foreground">none</span>
      return cs ? <div>{cs.map((c) => <ClaimLine key={c.claim_id} c={c} />)}</div> : null
    }),
  })) })

  return groups
}
