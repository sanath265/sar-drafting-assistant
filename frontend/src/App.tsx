import { FileSearch, GitCompareArrows, MessageSquareText, PenLine, ShieldCheck } from "lucide-react"
import { useEffect, useMemo, useState } from "react"

import { AskPanel } from "@/components/AskPanel"
import { CasePanel } from "@/components/CasePanel"
import { ComparePanel } from "@/components/ComparePanel"
import { DraftPanel } from "@/components/DraftPanel"
import { Guide } from "@/components/Guide"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import type { CaseDetail, CaseSummary } from "@/lib/api"
import { api } from "@/lib/api"
import { cn } from "@/lib/utils"

type Page = "draft" | "compare" | "ask"

const PAGES: { id: Page; label: string; hint: string; icon: typeof PenLine }[] = [
  { id: "draft", label: "Draft & review", hint: "Generate one draft and review its claims", icon: PenLine },
  { id: "compare", label: "Compare drafts", hint: "Compare drafting methods against the case answer key", icon: GitCompareArrows },
  { id: "ask", label: "Ask", hint: "Question the selected case", icon: MessageSquareText },
]

function pageFromHash(): Page {
  const h = window.location.hash.replace("#", "")
  return (["draft", "compare", "ask"] as Page[]).includes(h as Page) ? (h as Page) : "draft"
}

export default function App() {
  const [status, setStatus] = useState<{ llm_configured: boolean; provider: string; model: string } | null>(null)
  const [systems, setSystems] = useState<Record<string, string>>({})
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [caseId, setCaseId] = useState("")
  const [detail, setDetail] = useState<CaseDetail | null>(null)
  const [focus, setFocus] = useState<string[]>([])
  const [evidenceOpen, setEvidenceOpen] = useState(false)
  const [page, setPage] = useState<Page>(pageFromHash)
  const [error, setError] = useState("")

  useEffect(() => {
    Promise.all([api.status(), api.systems(), api.cases()])
      .then(([s, sys, cs]) => { setStatus(s); setSystems(sys); setCases(cs); setCaseId(cs[0]?.case_id ?? "") })
      .catch((e) => setError(`Cannot reach the backend: ${e.message}. Is scripts/serve.py running?`))
    const onHash = () => setPage(pageFromHash())
    window.addEventListener("hashchange", onHash)
    return () => window.removeEventListener("hashchange", onHash)
  }, [])

  useEffect(() => {
    if (!caseId) return
    let current = true
    api.caseDetail(caseId).then((result) => { if (current) setDetail(result) })
      .catch((e) => { if (current) setError(e.message) })
    return () => { current = false }
  }, [caseId])

  const meta = useMemo(() => cases.find((c) => c.case_id === caseId), [cases, caseId])
  const caseItems = cases.map((c) => ({ value: c.case_id, label: `${c.case_id} · ${c.title}` }))
  const go = (p: Page) => { window.location.hash = p; setPage(p) }
  const selectCase = (id: string) => {
    if (id === caseId) return
    setCaseId(id)
    setDetail(null)
    setFocus([])
    setEvidenceOpen(false)
    setError("")
  }
  const focusEvidence = (ids: string[]) => {
    setFocus(ids)
    if (ids.length) setEvidenceOpen(true)
  }

  return (
    <div className="flex h-screen flex-col bg-muted/30">
      <header className="shrink-0 border-b bg-background">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-2.5">
          <div className="flex items-center gap-2">
            <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <FileSearch className="size-4" />
            </div>
            <div className="leading-tight">
              <div className="font-semibold">SAR Drafting Assistant</div>
              <div className="flex items-center gap-1 text-[11px] text-amber-700">
                <ShieldCheck className="size-3" /> Synthetic data · human-review drafts only
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-muted-foreground">Case</span>
            <Select items={caseItems} value={caseId || null} onValueChange={(v) => v && selectCase(v)}>
            <SelectTrigger aria-label="Case" className="w-[min(340px,calc(100vw-6rem))]"><SelectValue placeholder="Loading cases…" /></SelectTrigger>
              <SelectContent>{caseItems.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
            </Select>
            {meta && <span className="hidden text-xs text-muted-foreground xl:inline">{meta.stratum.replaceAll("_", " ")}</span>}
          </div>

          <div className="ml-auto flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            {status && (status.llm_configured ? <>LLM <b className="text-foreground">{status.provider}</b> · {status.model}</>
              : "Rules-based template and evidence search available")}
            <Guide />
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 sm:px-5">
          {PAGES.map(({ id, label, hint, icon: Icon }) => (
            <button key={id} type="button" title={hint} onClick={() => go(id)}
              className={cn(
                "flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition-colors",
                page === id ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
              )}>
              <Icon className="size-4" /> {label}
            </button>
          ))}
        </nav>
      </header>

      {error && <div className="px-5 pt-3 text-sm text-red-700">{error}</div>}

      <div className="relative flex min-h-0 flex-1">
        {page !== "compare" && (
          <aside className="hidden w-[360px] shrink-0 overflow-y-auto border-r bg-background lg:block">
            <CasePanel detail={detail} focus={focus} onFocus={focusEvidence} />
          </aside>
        )}
        <main className="min-w-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-[1500px] p-3 sm:p-5">
            {page !== "compare" && (
              <details className="mb-4 rounded-lg border bg-background lg:hidden" open={evidenceOpen}
                onToggle={(event) => setEvidenceOpen(event.currentTarget.open)}>
                <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Case evidence and open questions</summary>
                {evidenceOpen && <div className="max-h-72 overflow-y-auto overscroll-contain">
                  <CasePanel detail={detail} focus={focus} onFocus={focusEvidence} />
                </div>}
              </details>
            )}
            {caseId && page === "draft" && (
              <DraftPanel key={caseId} caseId={caseId} systems={systems} focus={focus} onFocus={focusEvidence}
                timeline={detail?.timeline ?? []} llmConfigured={status?.llm_configured ?? false} />
            )}
            {caseId && page === "compare" && (
              <ComparePanel key={caseId} caseId={caseId} systems={systems} evidence={detail?.evidence ?? []} />
            )}
            {caseId && page === "ask" && <AskPanel caseId={caseId} focus={focus} onFocus={focusEvidence} />}
          </div>
        </main>
      </div>
    </div>
  )
}
