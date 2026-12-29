"""Scores one coach reply against an eval case. Pure functions: no network, unit-tested."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set

from aphelion.calculator import Profile, estimate, us_average

# A footprint figure: "1,880 kg", "15 640 kg" (narrow no-break space), "1.9 t", "2 tonnes", "22%".
_SEP = ",\u00a0\u202f\u2009 "  # thousands separators models use: comma, (narrow) no-break/thin/plain space
_NUMBER = re.compile(
    rf"(?<![\w.])(\d{{1,3}}(?:[{_SEP}]\d{{3}})+|\d+(?:\.\d+)?)\s*(kg|tonnes?|tons?|t(?![a-z])|%|percent)",
    re.IGNORECASE,
)
# Published context is allowed when it names its source (the coach prompt permits this for questions
# the calculator can't answer); such figures are reported separately, not counted as made up.
_SOURCE_WORDS = ("iea", "icct", "epa", "egrid", "greet", "argonne", "desnz", "ipcc", "lbnl",
                 "lawrence berkeley", "international energy agency", "eia", "our world in data")
_CATEGORIES = ("electricity", "heating", "driving", "flights", "diet")


@dataclass
class Grade:
    checks: Dict[str, bool] = field(default_factory=dict)
    numbers_total: int = 0
    numbers_grounded: int = 0
    numbers_cited: int = 0  # published context with a named source: allowed, reported separately
    ungrounded: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(self.checks.values())


# ---------- number grounding ----------


def extract_figures(text: str) -> List[Dict[str, Any]]:
    """Footprint figures in a reply, normalized to kg or percent."""
    out = []
    for m in _NUMBER.finditer(text):
        value = float(re.sub(f"[{_SEP}]", "", m.group(1)))
        unit = m.group(2).lower()
        if unit in ("%", "percent"):
            out.append({"text": m.group(0), "kind": "pct", "value": value, "pos": m.start()})
        elif unit == "kg":
            out.append({"text": m.group(0), "kind": "kg", "value": value, "pos": m.start()})
        else:  # tonnes
            out.append({"text": m.group(0), "kind": "t", "value": value * 1000, "pos": m.start()})
    return out


# Sentence ends: newline, or . ! ? followed by whitespace, except after a lone capital ("U.S.", "e.g. A.").
_SENTENCE_END = re.compile(r"\n|(?<![A-Z])(?<!\b[A-Z])[.!?](?=\s)")


def _sentence_at(text: str, pos: int) -> str:
    start = 0
    for m in _SENTENCE_END.finditer(text):
        if m.end() <= pos:
            start = m.end()
        else:
            return text[start:m.start()]
    return text[start:]


def cites_source(text: str, pos: int) -> bool:
    s = _sentence_at(text, pos).lower()
    return any(w in s for w in _SOURCE_WORDS)


def _walk_numbers(obj: Any) -> Iterable[float]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        yield float(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk_numbers(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_numbers(v)


def _shares(breakdown: Dict[str, float]) -> Iterable[float]:
    total = breakdown.get("total") or 0
    if total:
        for c in _CATEGORIES:
            if c in breakdown:
                yield breakdown[c] / total * 100


def allowed_values(profile: Profile, tool_results: List[Dict[str, Any]]) -> Dict[str, Set[float]]:
    """Numbers the coach may state: tool results, the context it was given (its estimate and the
    US average), plus trivial derivations (category before−after, category share of total)."""
    kg: Set[float] = set()
    pct: Set[float] = set()
    breakdowns = [estimate(profile).to_dict(), us_average().to_dict()]
    for r in tool_results:
        for n in _walk_numbers(r):
            kg.add(abs(n))
        if "delta_pct" in r:
            pct.add(abs(float(r["delta_pct"])))
        if "before" in r and "after" in r:
            breakdowns += [r["before"], r["after"]]
            for c in _CATEGORIES + ("total",):
                if c in r["before"] and c in r["after"]:
                    kg.add(abs(r["before"][c] - r["after"][c]))
                    if r["before"][c]:
                        pct.add(abs(r["before"][c] - r["after"][c]) / r["before"][c] * 100)
        elif "total" in r:
            breakdowns.append(r)
    for b in breakdowns:
        kg.update(abs(float(v)) for v in b.values())
        pct.update(_shares(b))
    # Comparisons with the US average ("12% above average", "+1,910 kg heating"), total and by category.
    you, avg = breakdowns[0], breakdowns[1]
    for c in _CATEGORIES + ("total",):
        kg.add(abs(you[c] - avg[c]))
        if avg[c]:
            pct.add(abs(you[c] - avg[c]) / avg[c] * 100)
    return {"kg": kg, "pct": pct}


def is_grounded(fig: Dict[str, Any], allowed: Dict[str, Set[float]]) -> bool:
    v = fig["value"]
    if fig["kind"] == "pct":
        return any(abs(v - a) <= 1.0 for a in allowed["pct"])
    # kg: nearest-10 rounding; tonnes: stated to 1 decimal (±50 kg). Plus 2% for "about" phrasing.
    slack = 50 if fig["kind"] == "t" else 10
    return any(abs(v - a) <= max(slack, 0.02 * a) for a in allowed["kg"])


# ---------- behavior checks ----------


def _matches(change: Dict[str, Any], expected: Dict[str, Any]) -> bool:
    for k, want in expected.items():
        got = change.get(k)
        if isinstance(want, (int, float)) and not isinstance(want, bool):
            try:
                got = float(got)
            except (TypeError, ValueError):
                return False
            if abs(got - want) > max(0.1 * abs(want), 0.01):
                return False
        elif got != want:
            return False
    return True


def _simulations(tool_calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Successful simulate_change calls, as their (applied) change dicts."""
    return [c["result"]["change"] for c in tool_calls
            if c["name"] == "simulate_change" and "change" in c.get("result", {})]


def grade(case: Dict[str, Any], profile: Profile, reply: str, tool_calls: List[Dict[str, Any]],
          empty_reply_text: Optional[str] = None) -> Grade:
    g = Grade()
    text = reply.lower()
    g.checks["non_empty"] = bool(reply.strip()) and reply != empty_reply_text
    sims = _simulations(tool_calls)
    checks = case.get("checks", {})

    if "tool_change" in checks:
        g.checks["tool_change"] = any(_matches(s, checks["tool_change"]) for s in sims)
    if "any_tool_change" in checks:
        g.checks["any_tool_change"] = any(_matches(s, e) for s in sims for e in checks["any_tool_change"])
    if "min_simulations" in checks:
        g.checks["min_simulations"] = len(sims) >= checks["min_simulations"]
    if "mentions_any" in checks:
        g.checks["mentions_any"] = any(k.lower() in text for k in checks["mentions_any"])
    if "not_contains" in checks:
        g.checks["not_contains"] = not any(k.lower() in text for k in checks["not_contains"])
    if checks.get("asks_question"):
        g.checks["asks_question"] = "?" in reply

    if case.get("grounded_numbers", True):
        allowed = allowed_values(profile, [c["result"] for c in tool_calls])
        for fig in extract_figures(reply):
            g.numbers_total += 1
            if is_grounded(fig, allowed):
                g.numbers_grounded += 1
            elif cites_source(reply, fig["pos"]):
                g.numbers_cited += 1
            else:
                g.ungrounded.append(fig["text"])
        g.checks["numbers_grounded"] = not g.ungrounded
    return g
