// Small shared presentational pieces.
import { CheckCircle2, CircleAlert, CircleHelp, XCircle } from "lucide-react"
import type { ReactNode } from "react"

import { Badge } from "@/components/ui/badge"
import type { Status, TimelineEntry } from "@/lib/api"
import { cn } from "@/lib/utils"

const STATUS_STYLE: Record<Status, string> = {
  supported: "bg-emerald-50 text-emerald-700 border-emerald-200",
  needs_review: "bg-amber-50 text-amber-800 border-amber-200",
  partially_supported: "bg-amber-50 text-amber-800 border-amber-200",
  unsupported: "bg-red-50 text-red-700 border-red-200",
  contradicted: "bg-red-50 text-red-700 border-red-200",
}

export function StatusBadge({ status }: { status: Status }) {
  return (
    <Badge variant="outline" className={cn("font-medium", STATUS_STYLE[status])}>
      {status.replace("_", " ")}
    </Badge>
  )
}

export function IdChip({ id, active, onClick }: { id: string; active?: boolean; onClick?: () => void }) {
  const className = cn(
    "inline-block rounded-md border px-1.5 py-0.5 font-mono text-[11px] transition-colors",
    active ? "border-primary bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
  )
  if (!onClick) return <span className={className}>{id}</span>
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(className, "hover:underline")}
    >
      {id}
    </button>
  )
}

export function Check({ ok, warn, children }: { ok: boolean; warn?: boolean; children?: ReactNode }) {
  const Icon = ok ? CheckCircle2 : warn ? CircleHelp : XCircle
  return (
    <span className={cn("inline-flex items-center gap-1.5", ok ? "text-emerald-700" : warn ? "text-amber-700" : "text-red-700")}>
      <Icon className="size-4 shrink-0" />
      {children}
    </span>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
      <CircleAlert className="size-4" />
      {children}
    </div>
  )
}

export function SectionLabel({ children }: { children: ReactNode }) {
  return <div className="mb-2 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">{children}</div>
}

export function Timeline({ rows }: { rows: TimelineEntry[] }) {
  const hasBankingDetails = rows.some((r) => r.instrument || r.channel || r.location)
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            {["Source", "Date", "Direction", "Amount", "Counterparty", ...(hasBankingDetails ? ["Method and location"] : []), "Status", "In totals"].map((h) => (
              <th key={h} className="px-2 py-1.5 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.source_id} className={cn("border-b last:border-0", !r.in_totals && "text-muted-foreground")}>
              <td className="px-2 py-1.5 font-mono text-xs">{r.source_id}</td>
              <td className="px-2 py-1.5">
                {r.date}
                {r.order_uncertain && <span className="ml-1 text-xs text-amber-700">(order uncertain)</span>}
              </td>
              <td className="px-2 py-1.5">{r.direction === "in" ? "Incoming" : "Outgoing"}</td>
              <td className="px-2 py-1.5 tabular-nums">{r.currency} {Number(r.amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}</td>
              <td className="px-2 py-1.5">{r.counterparty || <span className="text-red-700">missing</span>}</td>
              {hasBankingDetails && <td className="px-2 py-1.5">{[r.instrument, r.channel, r.location].filter(Boolean).join(" · ") || "Unknown"}</td>}
              <td className="px-2 py-1.5">{r.status_label}</td>
              <td className="px-2 py-1.5">{r.in_totals ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
