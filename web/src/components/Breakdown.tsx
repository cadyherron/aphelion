import { CATEGORIES, type Estimate } from "../api";
import { CATEGORY_LABEL, tonnes } from "../format";

type Props = { estimate: Estimate; benchmark?: Estimate };

export default function Breakdown({ estimate, benchmark }: Props) {
  const max = Math.max(...CATEGORIES.map((c) => Math.max(estimate[c], benchmark?.[c] ?? 0)), 1);
  const sorted = [...CATEGORIES].sort((a, b) => estimate[b] - estimate[a]);
  return (
    <>
      <ul className="breakdown">
        {sorted.map((c) => {
          const pct = estimate.total ? Math.round((estimate[c] / estimate.total) * 100) : 0;
          return (
            <li key={c}>
              <span className="cat">{CATEGORY_LABEL[c]}</span>
              <span className="bar-track">
                <span className="bar" style={{ width: `${(estimate[c] / max) * 100}%` }} />
                {benchmark && (
                  <span
                    className="avg-mark"
                    style={{ left: `${(benchmark[c] / max) * 100}%` }}
                    title={`Average American: ${tonnes(benchmark[c])}`}
                  />
                )}
              </span>
              <span className="val">
                {tonnes(estimate[c])} <small>{pct}%</small>
              </span>
            </li>
          );
        })}
      </ul>
      {benchmark && (
        <p className="legend">
          <span className="avg-swatch" aria-hidden /> Average American
        </p>
      )}
    </>
  );
}
