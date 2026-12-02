// "Compare with answer key" view. Evaluation only: shown after a draft exists.
import { FlaskConical } from "lucide-react"

import { Check, SectionLabel } from "@/components/bits"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import type { GoldComparison } from "@/lib/api"
import { money } from "@/lib/api"

export function GoldPanel({ cmp, onFocus }: { cmp: GoldComparison; onFocus: (ids: string[]) => void }) {
  return (
    <div className="space-y-5 text-sm">
      <Alert>
        <FlaskConical />
        <AlertTitle>Evaluation only</AlertTitle>
        <AlertDescription>
          The answer key is never used to draft or retrieve. Annotations are {cmp.annotation_status.replaceAll("_", " ")}.
        </AlertDescription>
      </Alert>

      <div>
        <SectionLabel>Required facts ({cmp.required_facts.filter((f) => f.found).length}/{cmp.required_facts.length} covered)</SectionLabel>
        <ul className="space-y-2">
          {cmp.required_facts.map((f) => (
            <li key={f.id} className="cursor-pointer rounded-md border p-2 hover:bg-muted/50" onClick={() => onFocus(f.evidence_ids)}>
              <Check ok={f.found}>{f.statement}</Check>
              <div className="mt-1 pl-6 text-xs text-muted-foreground">
                Needs [{f.evidence_ids.join(", ")}]
                {f.missing_ids.length > 0 && <span className="text-red-700"> · not cited: {f.missing_ids.join(", ")}</span>}
                {f.claim_ids.length > 0 && <> · related claims {f.claim_ids.join(", ")}</>}
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div>
        <SectionLabel>Totals</SectionLabel>
        <ul className="space-y-1">
          {cmp.totals.map((t) => (
            <li key={t.currency + t.direction}>
              <Check ok={t.match}>
                {t.direction === "in" ? "Incoming" : "Outgoing"} expected {money(t.currency, t.expected)} · draft{" "}
                {t.computed ? money(t.currency, t.computed) : "has no computed total"}
                {t.stated_in_claims.length > 0 && <span className="text-muted-foreground"> (stated in {t.stated_in_claims.join(", ")})</span>}
              </Check>
            </li>
          ))}
        </ul>
      </div>

      {[["Open questions", cmp.open_questions, cmp.extra_open_questions] as const,
        ["Conflicts and corrections", cmp.conflicts, cmp.extra_conflicts] as const].map(([title, items, extra]) => (
        <div key={title}>
          <SectionLabel>{title}</SectionLabel>
          {items.length === 0 && <div className="text-muted-foreground">None in the answer key.</div>}
          <ul className="space-y-1">
            {items.map((g) => (
              <li key={g.id} className="cursor-pointer" onClick={() => onFocus(g.evidence_ids)}>
                <Check ok={g.found}>{g.text}{g.claim_id && <span className="text-muted-foreground"> → {g.claim_id}</span>}</Check>
              </li>
            ))}
          </ul>
          {extra.length > 0 && (
            <div className="mt-2 text-xs text-amber-800">
              Raised by the draft but not in the answer key: {extra.map((e) => e.claim_id).join(", ")}
            </div>
          )}
        </div>
      ))}

      <div>
        <SectionLabel>Statements the draft must not make</SectionLabel>
        <ul className="space-y-1">
          {cmp.forbidden_statements.map((f) => (
            <li key={f.statement}>
              <Check ok={!f.violated}>
                “{f.statement}” {f.violated ? `appears in ${f.claim_ids.join(", ")}` : "not asserted"}
              </Check>
            </li>
          ))}
        </ul>
      </div>
      <p className="text-xs text-muted-foreground">{cmp.note}</p>
    </div>
  )
}
