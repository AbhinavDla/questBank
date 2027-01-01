import { shortDate } from "./weights";

type Point = { day: string; estimated_max: number };
const [WIDTH, HEIGHT, EDGE] = [320, 140, 12];

/** One line, drawn by hand: a chart library would be the biggest thing on the page. */
export function ProgressChart({ points, unit }: { points: Point[]; unit: string }) {
  const values = points.map((point) => point.estimated_max);
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const times = points.map((point) => Date.parse(point.day));
  const [first, last] = [times[0], times[times.length - 1]];
  const x = (i: number) =>
    EDGE + ((times[i] - first) / (last - first)) * (WIDTH - 2 * EDGE);
  const y = (value: number) =>
    HEIGHT - EDGE - ((value - low) / (high - low || 1)) * (HEIGHT - 2 * EDGE);
  return (
    <figure>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Estimated one-rep max, from ${values[0]} to ${values.at(-1)} ${unit}`}
        className="text-brand w-full"
      >
        <polyline
          points={values.map((value, i) => `${x(i)},${y(value)}`).join(" ")}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
        {values.map((value, i) => (
          <circle key={points[i].day} cx={x(i)} cy={y(value)} r="4" fill="currentColor">
            <title>{`${shortDate(points[i].day)}: ${value} ${unit}`}</title>
          </circle>
        ))}
      </svg>
      <figcaption className="text-muted flex justify-between text-sm">
        <span>{shortDate(points[0].day)}</span>
        <span>
          Lowest {low} {unit}, highest {high} {unit}
        </span>
        <span>{shortDate(points[points.length - 1].day)}</span>
      </figcaption>
    </figure>
  );
}
