// Generate a draft, review its claims, version, export, and compare with the answer key.
import { Download, FileJson, FlaskConical, Loader2, Sparkles } from "lucide-react"
import { useEffect, useState } from "react"

import { Empty, IdChip, SectionLabel, StatusBadge, Timeline } from "@/components/bits"
import { GoldPanel } from "@/components/GoldPanel"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import type { Claim, Draft, GoldComparison, SavedDraft, TimelineEntry } from "@/lib/api"
import { SECTION_TITLES, api } from "@/lib/api"
import { cn } from "@/lib/utils"

interface Props {
  caseId: string
  systems: Record<string, string>
  focus: string[]
  onFocus: (ids: string[]) => void
  timeline: TimelineEntry[]
}

export function DraftPanel({ caseId, systems, focus, onFocus, timeline }: Props) {
  const [system, setSystem] = useState("P")
  const [draft, setDraft] = useState<Draft | null>(null)
  const [saved, setSaved] = useState<SavedDraft[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [selected, setSelected] = useState<Claim | null>(null)
  const [gold, setGold] = useState<GoldComparison | null>(null)
  const [showGold, setShowGold] = useState(false)

  const refreshSaved = () => api.drafts(caseId).then(setSaved).catch(() => setSaved([]))

  useEffect(() => {
    setDraft(null); setSelected(null); setGold(null); setShowGold(false); setError("")
    refreshSaved()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseId])

  useEffect(() => {
    setGold(null)
    if (draft && showGold) api.gold(draft).then((g) => setGold(g.comparison)).catch((e) => setError(e.message))
  }, [draft, showGold])

  const show = (d: Draft) => { setDraft(d); setSelected(null) }

  async function generate() {
    setBusy(true); setError("")
    try { const d = await api.generate(caseId, system); show({ ...d, versions: [1] }); refreshSaved() }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }

  async function openSaved(id: string) {
    show(await api.draft(caseId, id))
  }

  async function openVersion(v: string) {
    if (draft) show(await api.draft(caseId, draft.draft_id, Number(v)))
  }

  const systemItems = Object.entries(systems).map(([k, v]) => ({ value: k, label: `${k} · ${v}` }))
  const savedItems = saved.map((s) => ({ value: s.draft_id, label: `${s.system} · ${s.created_at.replace("T", " ").slice(0, 16)} · v${s.versions.at(-1)}` }))

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Generate a draft</CardTitle>
          <CardDescription>Pick a system, generate, then review each claim against its evidence.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-2">
          <Select items={systemItems} value={system} onValueChange={(v) => v && setSystem(v as string)}>
            <SelectTrigger className="w-80"><SelectValue /></SelectTrigger>
            <SelectContent>{systemItems.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
          </Select>
          <Button onClick={generate} disabled={busy}>
            {busy ? <Loader2 className="animate-spin" /> : <Sparkles />} Generate
          </Button>
          {saved.length > 0 && (
            <Select items={savedItems} value={draft?.draft_id ?? null} onValueChange={(v) => v && openSaved(v as string)}>
              <SelectTrigger className="w-72"><SelectValue placeholder={`Saved drafts (${saved.length})`} /></SelectTrigger>
              <SelectContent>{savedItems.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
            </Select>
          )}
          {error && <div className="w-full text-sm text-red-700">{error}</div>}
        </CardContent>
      </Card>

      {!draft && <Empty>No draft open. Generate one or open a saved draft.</Empty>}

      {draft && (
        <div className={cn("grid gap-4", showGold && "2xl:grid-cols-[1fr_400px]")}>
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="flex items-center gap-2">
                  Draft {draft.system} <Badge variant="secondary">v{draft.version}</Badge>
                  {draft.repaired && <Badge variant="outline">repaired once</Badge>}
                  {draft.fallback && <Badge variant="destructive">template fallback</Badge>}
                </CardTitle>
                <div className="flex flex-wrap items-center gap-2">
                  {(draft.versions?.length ?? 0) > 1 && (
                    <Select items={draft.versions!.map((v) => ({ value: String(v), label: `version ${v}` }))}
                      value={String(draft.version)} onValueChange={(v) => v && openVersion(v as string)}>
                      <SelectTrigger size="sm" className="w-32"><SelectValue /></SelectTrigger>
                      <SelectContent>{draft.versions!.map((v) => <SelectItem key={v} value={String(v)}>version {v}</SelectItem>)}</SelectContent>
                    </Select>
                  )}
                  <Button size="sm" variant={showGold ? "default" : "outline"} onClick={() => setShowGold(!showGold)}>
                    <FlaskConical /> Answer key
                  </Button>
                  <a href={api.exportUrl(draft, "md")}><Button size="sm" variant="outline"><Download /> Markdown</Button></a>
                  <a href={api.exportUrl(draft, "json")}><Button size="sm" variant="outline"><FileJson /> JSON</Button></a>
                </div>
              </div>
              <CardDescription>
                {draft.model || "no LLM"} · {draft.llm_calls} LLM call(s) · {draft.latency_s}s ·{" "}
                {Object.entries(draft.status_counts).filter(([, n]) => n).map(([k, n]) => `${k.replace("_", " ")} ${n}`).join(" · ")}
                {draft.errors.length > 0 && <div className="text-amber-800">{draft.errors.join(" ")}</div>}
                {draft.omitted_evidence.length > 0 && <div>Not in packet: {draft.omitted_evidence.join(", ")}</div>}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-1">
              <ClaimList claims={draft.claims} selected={selected} focus={focus}
                onSelect={(c) => { setSelected(c); onFocus(c.evidence_ids) }} />
              {selected && (
                <ClaimEditor key={`${draft.version}-${selected.claim_id}`} claim={selected} draft={draft}
                  onSaved={(d) => { show(d); refreshSaved() }} />
              )}
              <p className="pt-3 text-xs text-muted-foreground italic">{draft.label}</p>
            </CardContent>
          </Card>
          {showGold && (
            <Card className="h-fit">
              <CardHeader><CardTitle>Compare with answer key</CardTitle></CardHeader>
              <CardContent>{gold ? <GoldPanel cmp={gold} onFocus={onFocus} /> : <Loader2 className="animate-spin" />}</CardContent>
            </Card>
          )}
        </div>
      )}

      {timeline.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Transaction timeline</CardTitle><CardDescription>Every row with its status; greyed rows are excluded from totals.</CardDescription></CardHeader>
          <CardContent><Timeline rows={timeline} /></CardContent>
        </Card>
      )}
    </div>
  )
}

export function ClaimList({ claims, selected, focus, onSelect, compact }: {
  claims: Claim[]; selected?: Claim | null; focus: string[]; onSelect: (c: Claim) => void; compact?: boolean
}) {
  let section = ""
  return (
    <div className="space-y-1.5">
      {claims.map((c) => {
        const header = c.section !== section ? (section = c.section) : null
        return (
          <div key={c.claim_id}>
            {header && !compact && <SectionLabel>{SECTION_TITLES[header] ?? header}</SectionLabel>}
            <button
              type="button"
              onClick={() => onSelect(c)}
              className={cn(
                "w-full rounded-lg border p-2.5 text-left text-sm transition-colors hover:bg-muted/40",
                selected?.claim_id === c.claim_id && "border-primary ring-2 ring-primary/20",
                c.review === "rejected" && "line-through opacity-50",
                c.evidence_ids.some((i) => focus.includes(i)) && selected?.claim_id !== c.claim_id && "bg-amber-50/60",
              )}
            >
              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                <span className="font-mono text-[11px] text-muted-foreground">{c.claim_id}</span>
                <StatusBadge status={c.status} />
                <span className="text-xs text-muted-foreground">{c.claim_type}</span>
                {c.review !== "pending" && <Badge variant="secondary">{c.review}</Badge>}
              </div>
              <div>{c.text}</div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {c.evidence_ids.length ? c.evidence_ids.map((i) => <IdChip key={i} id={i} active={focus.includes(i)} />)
                  : <span className="text-xs text-red-700">no citation</span>}
              </div>
              {c.issues.length > 0 && <div className="mt-1.5 text-xs text-amber-800">{c.issues.join(" ")}</div>}
            </button>
          </div>
        )
      })}
    </div>
  )
}

function ClaimEditor({ claim, draft, onSaved }: { claim: Claim; draft: Draft; onSaved: (d: Draft) => void }) {
  const [text, setText] = useState(claim.text)
  const [ids, setIds] = useState(claim.evidence_ids.join(", "))
  const [comment, setComment] = useState(claim.review_comment)
  const [reviewer, setReviewer] = useState(() => localStorage.getItem("reviewer") ?? "reviewer")
  const [error, setError] = useState("")

  async function save(decision?: string) {
    setError("")
    localStorage.setItem("reviewer", reviewer)
    try {
      const d = await api.review(draft, reviewer || "reviewer", [{
        claim_id: claim.claim_id, text, comment, ...(decision ? { decision } : {}),
        evidence_ids: ids.split(",").map((s) => s.trim()).filter(Boolean),
      }])
      onSaved(d)
    } catch (e) { setError((e as Error).message) }
  }

  return (
    <div className="mt-4 space-y-2 rounded-lg border bg-muted/30 p-3">
      <SectionLabel>Review {claim.claim_id}</SectionLabel>
      <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} />
      <div className="grid gap-2 sm:grid-cols-3">
        <Input value={ids} onChange={(e) => setIds(e.target.value)} placeholder="Evidence IDs, comma separated" className="sm:col-span-2" />
        <Input value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Reviewer name" />
      </div>
      <Input value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Comment (optional)" />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={() => save("accepted")}>Accept</Button>
        <Button size="sm" variant="outline" onClick={() => save("rejected")}>Reject</Button>
        <Button size="sm" variant="secondary" onClick={() => save()}>Save edit</Button>
      </div>
      <p className="text-xs text-muted-foreground">Each save creates a new version. Edited claims are re-checked and lose any earlier decision.</p>
      {error && <div className="text-sm text-red-700">{error}</div>}
    </div>
  )
}
