"""Run the coach eval cases against one or more model profiles and summarize.

    cd agent && source .venv/bin/activate
    set -a && . ./.env && set +a
    python -m evals.run                                   # every profile with a key, 2 repeats
    python -m evals.run --profiles fireworks-nemotron-lightning --repeats 1 --cases ev-suburban

Calls real model APIs and costs real (small) money. Not run in CI; the grader is unit-tested.
Raw results go to evals/results/ (gitignored); the summary is printed as Markdown.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from aphelion.agent_loop import EMPTY_REPLY, run_agent
from aphelion.calculator import PERSONAS, inference_footprint
from aphelion.config import Settings
from aphelion.model_client import ModelError, OpenAICompatibleClient
from aphelion.model_profiles import load_profiles

from .grader import grade

HERE = Path(__file__).parent


def load_cases() -> List[Dict[str, Any]]:
    return json.loads((HERE / "cases.json").read_text())["cases"]


def run_one(client: OpenAICompatibleClient, case: Dict[str, Any]) -> Dict[str, Any]:
    profile = PERSONAS[case["persona"]]["profile"]
    history = [*case.get("history", []), {"role": "user", "content": case["message"]}]
    t0 = time.time()
    try:
        r = run_agent(client, profile, [], history)
    except ModelError as e:
        return {"error": str(e), "latency_s": time.time() - t0}
    g = grade(case, profile, r.reply, r.tool_calls, EMPTY_REPLY)
    return {
        "latency_s": time.time() - t0,
        "input_tokens": r.input_tokens,
        "output_tokens": r.output_tokens,
        "reply": r.reply,
        "tool_calls": r.tool_calls,
        "checks": g.checks,
        "passed": g.passed,
        "numbers_total": g.numbers_total,
        "numbers_grounded": g.numbers_grounded,
        "numbers_cited": g.numbers_cited,
        "ungrounded": g.ungrounded,
    }


def _p90(xs: List[float]) -> float:
    return sorted(xs)[max(0, int(round(0.9 * len(xs))) - 1)] if xs else 0.0


def summarize(name: str, runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok = [r for r in runs if "error" not in r]
    profile = load_profiles()[name]
    lat = [r["latency_s"] for r in ok]
    cost = None
    if profile.price and ok:
        cost = statistics.mean(profile.price.cost_usd(r["input_tokens"], r["output_tokens"]) for r in ok)
    nums = sum(r["numbers_total"] - r.get("numbers_cited", 0) for r in ok)
    return {
        "profile": name,
        "model": profile.model_label,
        "runs": len(runs),
        "errors": len(runs) - len(ok),
        "pass_rate": sum(r["passed"] for r in ok) / len(runs) if runs else 0,
        "grounded_rate": sum(r["numbers_grounded"] for r in ok) / nums if nums else 1.0,
        "empty_replies": sum(not r["checks"].get("non_empty", True) for r in ok),
        "latency_median_s": statistics.median(lat) if lat else 0,
        "latency_p90_s": _p90(lat),
        "output_tokens_mean": statistics.mean(r["output_tokens"] for r in ok) if ok else 0,
        "input_tokens_mean": statistics.mean(r["input_tokens"] for r in ok) if ok else 0,
        "cost_per_chat_usd": cost,
        "wh_per_chat": statistics.mean(inference_footprint(r["output_tokens"])["wh"] for r in ok) if ok else 0,
    }


def markdown(summaries: List[Dict[str, Any]], per_case: Dict[str, Dict[str, str]], cases: List[Dict[str, Any]]) -> str:
    lines = [
        "| Profile | Pass rate | Numbers grounded | Median / p90 latency | Out tokens | Cost / chat | Wh / chat | Errors |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        cost = f"${s['cost_per_chat_usd']:.4f}" if s["cost_per_chat_usd"] is not None else "n/a"
        lines.append(
            f"| {s['profile']} | {s['pass_rate']:.0%} | {s['grounded_rate']:.0%} | "
            f"{s['latency_median_s']:.1f} / {s['latency_p90_s']:.1f} s | {s['output_tokens_mean']:.0f} | "
            f"{cost} | {s['wh_per_chat']:.2f} | {s['errors'] + s['empty_replies']} |"
        )
    names = [s["profile"] for s in summaries]
    lines += ["", "| Case | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for c in cases:
        lines.append(f"| {c['id']} | " + " | ".join(per_case[c["id"]].get(n, "") for n in names) + " |")
    return "\n".join(lines)


def _per_case(results: List[Dict[str, Any]], names: List[str], cases: List[Dict[str, Any]]) -> Dict[str, Dict[str, str]]:
    per_case: Dict[str, Dict[str, str]] = {c["id"]: {} for c in cases}
    for c in cases:
        for n in names:
            rs = [r for r in results if r["profile"] == n and r["case"] == c["id"]]
            passed = sum(r.get("passed", False) for r in rs)
            failed = sorted({k for r in rs for k, v in r.get("checks", {}).items() if not v} |
                            ({"error"} if any("error" in r for r in rs) else set()))
            per_case[c["id"]][n] = f"{passed}/{len(rs)}" + (f" ({', '.join(failed)})" if failed else "")
    return per_case


def regrade(path: Path) -> None:
    data = json.loads(path.read_text())
    cases = {c["id"]: c for c in load_cases()}
    results = data["results"]
    for r in results:
        if "error" in r:
            continue
        case = cases[r["case"]]
        g = grade(case, PERSONAS[case["persona"]]["profile"], r["reply"], r["tool_calls"], EMPTY_REPLY)
        r.update(checks=g.checks, passed=g.passed, numbers_total=g.numbers_total,
                 numbers_grounded=g.numbers_grounded, numbers_cited=g.numbers_cited, ungrounded=g.ungrounded)
    names = list(dict.fromkeys(r["profile"] for r in results))
    summaries = [summarize(n, [r for r in results if r["profile"] == n]) for n in names]
    ordered = [c for c in load_cases() if any(r["case"] == c["id"] for r in results)]
    md = markdown(summaries, _per_case(results, names, ordered), ordered)
    out = path.with_name(path.stem + "-regraded")
    out.with_suffix(".json").write_text(json.dumps({"summaries": summaries, "results": results}, indent=1))
    out.with_suffix(".md").write_text(md + "\n")
    print(md)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profiles", nargs="*", help="default: every profile whose API key is set")
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--cases", nargs="*", help="case ids (default: all)")
    ap.add_argument("--regrade", metavar="RESULTS_JSON", help="re-score saved replies with the current grader (no API calls)")
    args = ap.parse_args()
    if args.regrade:
        return regrade(Path(args.regrade))

    profiles = load_profiles()
    names = args.profiles or [n for n, p in profiles.items() if p.api_key()]
    cases = [c for c in load_cases() if not args.cases or c["id"] in args.cases]
    clients = {n: OpenAICompatibleClient(Settings(), profile=profiles[n]) for n in names}

    jobs = [(n, c, i) for n in names for c in cases for i in range(args.repeats)]
    print(f"{len(jobs)} chats: {len(names)} profiles x {len(cases)} cases x {args.repeats} repeats")
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        results = list(pool.map(lambda j: {"profile": j[0], "case": j[1]["id"], "repeat": j[2],
                                           **run_one(clients[j[0]], j[1])}, jobs))

    summaries = [summarize(n, [r for r in results if r["profile"] == n]) for n in names]
    per_case = _per_case(results, names, cases)

    out_dir = HERE / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out_dir / f"run-{stamp}.json").write_text(json.dumps({"summaries": summaries, "results": results}, indent=1))
    md = markdown(summaries, per_case, cases)
    (out_dir / f"run-{stamp}.md").write_text(md + "\n")
    print(md)
    print(f"\nRaw results: evals/results/run-{stamp}.json")


if __name__ == "__main__":
    main()
