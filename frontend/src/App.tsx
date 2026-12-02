import { FileSearch, GitCompareArrows, MessageSquareText, PenLine, ShieldCheck } from "lucide-react"
import { useEffect, useMemo, useState } from "react"

import { AskPanel } from "@/components/AskPanel"
import { CasePanel } from "@/components/CasePanel"
import { ComparePanel } from "@/components/ComparePanel"
import { DraftPanel } from "@/components/DraftPanel"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import type { CaseDetail, CaseSummary } from "@/lib/api"
import { api } from "@/lib/api"
import { cn } from "@/lib/utils"

type Page = "draft" | "compare" | "ask"

const PAGES: { id: Page; label: string; hint: string; icon: typeof PenLine }[] = [
  { id: "draft", label: "Draft & review", hint: "Generate one draft and review its claims", icon: PenLine },
  { id: "compare", label: "Compare systems", hint: "Line up B0, B1, B2 and P against the answer key", icon: GitCompareArrows },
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
    setDetail(null); setFocus([])
    api.caseDetail(caseId).then(setDetail).catch((e) => setError(e.message))
  }, [caseId])

  const meta = useMemo(() => cases.find((c) => c.case_id === caseId), [cases, caseId])
  const caseItems = cases.map((c) => ({ value: c.case_id, label: `${c.case_id} · ${c.title}` }))
  const go = (p: Page) => { window.location.hash = p; setPage(p) }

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
            <Select items={caseItems} value={caseId || null} onValueChange={(v) => v && setCaseId(v as string)}>
              <SelectTrigger className="w-[340px]"><SelectValue placeholder="Loading cases…" /></SelectTrigger>
              <SelectContent>{caseItems.map((i) => <SelectItem key={i.value} value={i.value}>{i.label}</SelectItem>)}</SelectContent>
            </Select>
            {meta && <span className="hidden text-xs text-muted-foreground xl:inline">{meta.stratum.replaceAll("_", " ")}</span>}
          </div>

          <div className="ml-auto text-xs text-muted-foreground">
            {status && (status.llm_configured ? <>LLM <b className="text-foreground">{status.provider}</b> · {status.model}</>
              : "No LLM configured: template (B0) and retrieval only")}
          </div>
        </div>
        <nav className="flex gap-1 px-5">
          {PAGES.map(({ id, label, hint, icon: Icon }) => (
            <button key={id} type="button" title={hint} onClick={() => go(id)}
              className={cn(
                "flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
                page === id ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
              )}>
              <Icon className="size-4" /> {label}
            </button>
          ))}
        </nav>
      </header>

      {error && <div className="px-5 pt-3 text-sm text-red-700">{error}</div>}

      <div className="flex min-h-0 flex-1">
        {page !== "compare" && (
          <aside className="hidden w-[360px] shrink-0 overflow-y-auto border-r bg-background lg:block">
            <CasePanel detail={detail} focus={focus} onFocus={setFocus} />
          </aside>
        )}
        <main className="min-w-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-[1500px] p-5">
            {caseId && page === "draft" && (
              <DraftPanel caseId={caseId} systems={systems} focus={focus} onFocus={setFocus} timeline={detail?.timeline ?? []} />
            )}
            {caseId && page === "compare" && (
              <ComparePanel caseId={caseId} systems={systems} evidence={detail?.evidence ?? []} />
            )}
            {caseId && page === "ask" && <AskPanel caseId={caseId} focus={focus} onFocus={setFocus} />}
          </div>
        </main>
      </div>
    </div>
  )
}
