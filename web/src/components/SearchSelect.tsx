import { useId, useMemo, useState, type KeyboardEvent } from "react";
import type { Option } from "../api";

type Props = {
  label: string;
  options: Option[]; // excluding the "not sure" option, which is rendered as a button
  notSure?: Option;
  value?: string;
  placeholder?: string;
  onChange: (value: string) => void;
};

const MAX_RESULTS = 8;

/** Rank: exact code ("WA") → name starts with query → any word starts with query → contains. */
function rank(o: Option, q: string): number {
  const name = o.label.toLowerCase();
  if (o.value.toLowerCase() === q) return 0;
  if (name.startsWith(q)) return 1;
  if (name.split(/\s+/).some((w) => w.startsWith(q))) return 2;
  if (name.includes(q)) return 3;
  return -1;
}

/** Accessible type-ahead combobox (WAI-ARIA combobox + listbox pattern). */
export default function SearchSelect({ label, options, notSure, value, placeholder, onChange }: Props) {
  const id = useId();
  const listId = `${id}-list`;
  const selected = options.find((o) => o.value === value);
  const [query, setQuery] = useState(selected?.label ?? "");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q || (selected && query === selected.label)) return options.slice(0, MAX_RESULTS);
    return options
      .map((o) => ({ o, r: rank(o, q) }))
      .filter((x) => x.r >= 0)
      .sort((a, b) => a.r - b.r || a.o.label.localeCompare(b.o.label))
      .slice(0, MAX_RESULTS)
      .map((x) => x.o);
  }, [query, options, selected]);

  function choose(o: Option) {
    onChange(o.value);
    setQuery(o.label);
    setOpen(false);
  }

  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && open && results[active]) {
      e.preventDefault();
      choose(results[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="search-select">
      <input
        type="text"
        role="combobox"
        aria-label={label}
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={open && results[active] ? `${id}-opt-${results[active].value}` : undefined}
        className={`search-input${selected ? " has-value" : ""}`}
        placeholder={placeholder}
        value={query}
        autoComplete="off"
        spellCheck={false}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
          setActive(0);
        }}
        onFocus={() => setOpen(true)}
        // Delay so a click on an option registers before the list closes.
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKeyDown}
      />
      {open && (
        <ul id={listId} role="listbox" className="search-results">
          {results.length === 0 && <li className="search-empty">No match. Try "Not sure" below.</li>}
          {results.map((o, i) => (
            <li
              key={o.value}
              id={`${id}-opt-${o.value}`}
              role="option"
              aria-selected={o.value === value}
              className={`${i === active ? "active" : ""}${o.value === value ? " selected" : ""}`}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
              onClick={() => choose(o)}
            >
              {o.label}
            </li>
          ))}
        </ul>
      )}
      {notSure && (
        <div className="choices">
          <button
            type="button"
            role="radio"
            aria-checked={value === notSure.value}
            className={`choice unsure${value === notSure.value ? " selected" : ""}`}
            onClick={() => {
              onChange(notSure.value);
              setQuery("");
              setOpen(false);
            }}
          >
            <span>{notSure.label}</span>
          </button>
        </div>
      )}
    </div>
  );
}
