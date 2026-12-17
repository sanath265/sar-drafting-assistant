import { CircleHelp, X } from "lucide-react"
import { useRef } from "react"

import { Button } from "@/components/ui/button"
import { DRAFT_METHODS } from "@/lib/api"

export function Guide() {
  const dialog = useRef<HTMLDialogElement>(null)

  return (
    <>
      <Button size="sm" variant="outline" onClick={() => dialog.current?.showModal()}>
        <CircleHelp /> Drafting guide
      </Button>
      <dialog ref={dialog} aria-labelledby="guide-title"
        className="m-auto max-h-[85dvh] w-[min(42rem,calc(100%-2rem))] overflow-y-auto rounded-xl border bg-background p-5 text-foreground shadow-xl backdrop:bg-black/40 sm:p-6">
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 id="guide-title" className="text-lg font-semibold">Drafting guide</h2>
          <Button size="icon-sm" variant="ghost" aria-label="Close guide" onClick={() => dialog.current?.close()}><X /></Button>
        </div>
        <h3 className="font-semibold">Drafting methods</h3>
        <dl className="mt-2 divide-y rounded-lg border text-sm">
          {Object.entries(DRAFT_METHODS).map(([code, method]) => (
            <div key={code} className="grid gap-1 px-3 py-2.5 sm:grid-cols-[10rem_1fr]">
              <dt className="font-medium">{method.name} <span className="text-muted-foreground">({code})</span></dt>
              <dd className="text-muted-foreground">{method.description}</dd>
            </div>
          ))}
        </dl>
        <h3 className="mt-5 font-semibold">Reading a draft</h3>
        <p className="mt-2 text-sm text-muted-foreground">
          A Suspicious Activity Report (SAR) narrative explains who was involved, what happened, when and where it happened,
          how the activity occurred, and why it drew attention. Start with the reason for review, then read the transactions,
          investigator observations and documented follow-up.
        </p>
        <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-[9rem_1fr]">
          <dt className="font-medium">Source labels</dt>
          <dd className="text-muted-foreground">TX is a transaction, OBS is an investigator observation, NOTE is a case note, and CALC is a total calculated from ledger rows.</dd>
          <dt className="font-medium">Completed totals</dt>
          <dd className="text-muted-foreground">Incoming and outgoing posted activity are totaled separately by currency. Attempts, cancellations, duplicates and fully reversed activity are excluded.</dd>
          <dt className="font-medium">Answer key</dt>
          <dd className="text-muted-foreground">Reference annotations for the synthetic case used to compare draft coverage and evidence.</dd>
        </dl>
        <p className="mt-4 text-sm">
          <a className="font-medium text-primary underline underline-offset-4" href="https://www.fincen.gov/system/files/shared/sarnarrcompletguidfinal_112003.pdf#page=15"
            target="_blank" rel="noreferrer">FinCEN’s example bank narratives</a>
        </p>
      </dialog>
    </>
  )
}
