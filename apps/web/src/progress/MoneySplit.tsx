import type { Ledger } from "../pledge/useLedger";
import { formatCents } from "../pledge/money";

const PARTS = [
  { key: "earned_back", label: "Earned back", className: "bg-brand" },
  { key: "locked", label: "Still locked", className: "bg-locked" },
  { key: "at_risk", label: "On hold", className: "bg-risk" },
  { key: "forfeited", label: "Rolls over", className: "bg-muted" },
] as const;

export function MoneySplit({ ledger }: { ledger: Ledger }) {
  const total = PARTS.reduce((sum, part) => sum + ledger[part.key], 0);
  if (total === 0) return <p className="text-muted">No pledge yet.</p>;
  return (
    <figure className="card grid gap-3">
      {/* Decoration: the list below has the same numbers as text. */}
      <div className="flex h-4 gap-0.5 overflow-hidden rounded" aria-hidden="true">
        {PARTS.map((part) => (
          <div
            key={part.key}
            className={part.className}
            style={{ width: `${(ledger[part.key] / total) * 100}%` }}
          />
        ))}
      </div>
      <dl className="grid gap-1">
        {PARTS.map((part) => (
          <div key={part.key} className="flex items-baseline justify-between">
            <dt className="flex items-center gap-2">
              <span className={`size-3 rounded-sm ${part.className}`} />
              {part.label}
            </dt>
            <dd className="text-base">{formatCents(ledger[part.key])}</dd>
          </div>
        ))}
      </dl>
      {ledger.at_risk > 0 && (
        <p className="text-risk text-sm">
          {formatCents(ledger.at_risk)} is on hold. Do today's makeup to get it back.
        </p>
      )}
    </figure>
  );
}
