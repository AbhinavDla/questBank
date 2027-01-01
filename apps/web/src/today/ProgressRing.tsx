const LENGTH = 2 * Math.PI * 20; // the circle's outline, for radius 20

export function ProgressRing({ percent }: { percent: number }) {
  return (
    <svg viewBox="0 0 48 48" className="size-16" role="img" aria-label={`${percent}% done`}>
      <circle cx="24" cy="24" r="20" fill="none" strokeWidth="5" className="stroke-line" />
      <circle
        cx="24"
        cy="24"
        r="20"
        fill="none"
        strokeWidth="5"
        strokeLinecap="round"
        strokeDasharray={`${(LENGTH * percent) / 100} ${LENGTH}`}
        transform="rotate(-90 24 24)"
        className={percent > 0 ? "stroke-brand" : "stroke-transparent"}
      />
      <text
        x="24"
        y="28"
        textAnchor="middle"
        className="fill-ink text-[11px] font-semibold"
      >
        {percent}%
      </text>
    </svg>
  );
}
