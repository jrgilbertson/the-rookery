#!/usr/bin/env python3
"""Exercise the routing evidence script as a subprocess against synthetic data."""

from __future__ import annotations

import csv
import dataclasses
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SCRIPT = REPO_ROOT / "scripts" / "routing" / "evidence.py"
SYNTHETIC = HERE / "synthetic"
PACKAGED_ROWS = REPO_ROOT / "skills" / "repo-captain" / "assets" / "recommendations.csv"

failures: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        failures.append(message)


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False
    )


def _load_evidence() -> ModuleType:
    sys.dont_write_bytecode = True  # keep the import from leaving a __pycache__ in scripts/routing
    if "evidence_under_test" in sys.modules:
        return sys.modules["evidence_under_test"]
    spec = importlib.util.spec_from_file_location("evidence_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _required_attr(el: ElementTree.Element, name: str) -> str:
    value = el.get(name)
    assert value is not None, f"missing {name!r} attribute on <{el.tag}>"
    return value


def sections(output: str) -> dict[str, list[dict[str, str]]]:
    """Parse the report's tab-separated sections into rows keyed by header."""
    parsed: dict[str, list[dict[str, str]]] = {}
    name, header = None, None
    for line in output.splitlines()[1:]:
        if line.startswith("# "):
            name, header = line[2:], None
            parsed[name] = []
        elif name and header is None:
            header = line.split("\t")
        elif name and header is not None and line:
            parsed[name].append(dict(zip(header, line.split("\t"))))
    return parsed


def find(rows: list[dict[str, str]], **want: str) -> dict[str, str]:
    for row in rows:
        if all(row.get(key) == value for key, value in want.items()):
            return row
    failures.append(f"no row matching {want}")
    return {}


def broken_copy(mutate) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "data"
        shutil.copytree(SYNTHETIC, target)
        mutate(target)
        return run("report", "--data", str(target))


def check_report() -> None:
    result = run("report", "--data", str(SYNTHETIC))
    check(result.returncode == 0, f"report failed: {result.stdout}{result.stderr}")
    first = result.stdout.splitlines()[0] if result.stdout else ""
    check(first.startswith("OK "), f"line 1 is not an OK verdict: {first!r}")
    check("current-model settings per suite: Alder 10, Birch 7, Elm 6" in first and "anchor" not in first,
          f"line 1 should give each suite's count of current-model settings, with no anchor: {first!r}")
    check("outside the base: Cedar" in first, f"non-base suite not named: {first!r}")
    data = sections(result.stdout)
    suite, combined = data.get("suite figures", []), data.get("combined", [])

    # Both suites rank Gamma > Alpha > Beta at high, so the combined score must too.
    quality = {name: float(find(combined, model=name, effort="high").get("combined_quality", "nan"))
               for name in ("Gamma", "Alpha", "Beta")}
    check(quality["Gamma"] > quality["Alpha"] > quality["Beta"], f"combined order wrong: {quality}")

    solo = find(combined, model="Solo", effort="high")
    check(solo.get("suites") == "1 of 3", f"one-suite model not flagged: {solo}")
    check(find(combined, model="Alpha", effort="high").get("suites") == "3 of 3", "a model every suite tested is flagged wrongly")
    check(find(combined, model="Beta", effort="high").get("suites") == "2 of 3", "a model one suite skipped is flagged wrongly")
    check(find(suite, suite="Birch", model="Alpha", effort="high").get("minutes") == "9.0",
          "the suite figures should carry each setting's time per task")
    check(set(suite[0]) == {"suite", "model", "effort", "score", "pass_rate", "cost_usd", "minutes"}
          and "frontier" not in combined[0], "the report should show only figures the method uses")

    # The knee is the effort that is better value than every other effort of the model, where 1% more
    # quality is worth up to 5% more cost (each step's "break-even" is the N at which it starts to pay).
    knees = {row["model"]: row["effort"] for row in combined if row.get("best_value") == "yes"}
    # Alpha: low to medium breaks even at N 1.3, medium to high only at N 8.9.
    check(knees.get("Alpha") == "medium", f"Alpha should stop before its expensive step to high: {knees}")
    # Line doubles its cost at every step and each step breaks even by N 3.2, so it reaches its top effort.
    check(knees.get("Line") == "max", f"a model whose every step pays should reach its top effort: {knees}")
    # Peak scores less at max than at high for twice the cost, so max can't be its knee.
    check(knees.get("Peak") == "high", f"an effort a cheaper one beats must never be the knee: {knees}")
    # Twin: medium to high breaks even at N 2.8, high to max only at N 9.4.
    check(knees.get("Twin") == "high", f"Twin should take the cheap step and refuse the dear one: {knees}")
    # Thrift's low effort costs more and scores less than its medium.
    check(knees.get("Thrift") == "medium", f"a model whose lowest effort is beaten should start above it: {knees}")
    # Beta's first step breaks even only at N 16, so it stays at its lowest effort.
    check(knees.get("Beta") == "low", f"a model whose first step is too dear should stay at its lowest effort: {knees}")
    # Gamma's high effort scores far above its medium for twice the cost, so it beats every lower effort.
    check(knees.get("Gamma") == "high", f"a model whose top effort is the best value should reach it: {knees}")
    check(sum(1 for row in combined if row.get("best_value") not in ("", "yes")) == 0, "the best_value column should hold only yes or nothing")

    # The charted models at their knees, in order. Each goes ahead of the next when it is better
    # value over the suites both share, on the same N = 5 test. Gamma high beats Beta low on Alder
    # and Birch, Beta low beats the dearer Alpha medium there, and Alpha beats Solo on Alder.
    listed = [(row["model"], row["effort"]) for row in data.get("candidates", [])]
    check(listed == [("Gamma", "high"), ("Beta", "low"), ("Alpha", "medium"), ("Solo", "medium")],
          f"candidates should be in value order at each model's knee: {listed}")

    # Coding and Captain rows are computed directly from data without vendor everyday/flagship labels.
    rows = data.get("rows", [])
    check(bool(rows) and set(rows[0]) == {"role", "provider", "model", "effort", "score", "relative_cost"},
          f"rows section should emit role, provider, model, effort, score, relative_cost: {rows[:1]}")
    routine = [(row["provider"], row["model"], row["effort"]) for row in rows if row["role"] == "Executor (routine)"]
    check(routine == [("OpenAI", "Gamma", "high"), ("Anthropic", "Alpha", "medium")],
          f"Executor (routine) should pick each provider's first unrationed best-value model in value order: {routine}")
    hard = [(row["provider"], row["model"], row["effort"]) for row in rows if row["role"] == "Executor (hard)"]
    check(hard == [("OpenAI", "Gamma", "high"), ("Anthropic", "Alpha", "medium")],
          f"Executor (hard) should pick each provider's highest-quality best-value model by quality: {hard}")
    lead = [(row["provider"], row["model"], row["effort"]) for row in rows if row["role"] == "Captain"]
    check(lead == [("OpenAI", "Gamma", "high"), ("Anthropic", "Alpha", "medium")],
          f"Captain should rank each provider's top unrationed model by composite score: {lead}")
    # Report emits # tables (with ## subheadings and Inputs coverage on Captain) immediately before # names.
    check("# tables\n" in result.stdout and "# names\n" in result.stdout
          and result.stdout.index("# tables\n") < result.stdout.index("# names\n"),
          "report should print # tables before # names so # names remains the final section")
    tables_block = result.stdout.split("# tables\n", 1)[1].split("# names\n", 1)[0]
    for want in ("## Base", "| Model | Best value |", "| Suites |", "## Captain", "| Inputs | Score |", "## Writing"):
        check(want in tables_block, f"# tables should contain {want!r}: {tables_block[:400]}")
    # Preference rows weigh their sources equally. Fir puts Alpha 1.22 standard deviations
    # above the mean, Solo at it and Gamma 1.22 below, using Alpha's best effort and ignoring
    # the superseded Beta; Gorse, which skips Solo, puts Gamma one above and Alpha one below.
    # Each model averages only the sources that list it, so Solo (50.0) edges Gamma (48.8).
    preference = {row["model"]: row for row in data.get("preference", []) if row["role"] == "Writing"}
    check(set(preference) == {"Alpha", "Gamma", "Solo"}, f"preference rows should score each current model a source lists: {sorted(preference)}")
    check(preference.get("Alpha", {}).get("preference_score") == "51.1" and preference.get("Gamma", {}).get("preference_score") == "48.9",
          f"each source should count equally after standardizing: {preference}")
    check(preference.get("Solo", {}).get("preference_score") == "50.0" and preference.get("Solo", {}).get("sources") == "1 of 2",
          f"a model should average only the sources that list it: {preference.get('Solo')}")
    check([(row["provider"], row["model"]) for row in preference.values() if row["choice"]] == [("Anthropic", "Alpha"), ("OpenAI", "Solo")],
          f"each provider's best-scoring model should take its slot, best first: {preference}")
    check(preference.get("Alpha", {}).get("effort") == "medium", "a preference pick should list the model's best-value effort")
    # A report as of a date before a preference source's first read scores the row from the
    # sources read by then, instead of failing the whole report.
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "data"
        shutil.copytree(SYNTHETIC, target)
        results = target / "results.csv"
        results.write_text(results.read_text().replace(",2026-01-01,https://example.com/gorse", ",2026-02-01,https://example.com/gorse"))
        earlier = run("report", "--data", str(target), "--as-of", "2026-01-15")
        check(earlier.returncode == 0, f"a report before a preference source's first read should still run: {earlier.stdout[:200]}")
        writing = {row["model"]: row for row in sections(earlier.stdout).get("preference", []) if row["role"] == "Writing"}
        check(writing.get("Alpha", {}).get("sources") == "1 of 2",
              f"a preference source with no reads by the report date should be left out of the score: {writing}")
    # Combined cost is a multiple of each suite's typical current-model setting, not dollars no suite charged.
    check(find(combined, model="Alpha", effort="medium").get("relative_cost") == "1.49",
          "combined cost should be a multiple of a typical charted setting, not dollars")

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "data"
        shutil.copytree(SYNTHETIC, target)
        chart = target / "chart.json"
        chart.write_text(chart.read_text().replace(
            '"models": [', '"models": [\n    {"model": "Peak", "provider": "xAI", "status": "current"},\n'
            '    {"model": "Line", "provider": "Google", "status": "current"},'))
        names = target / "models.csv"
        names.write_text(names.read_text() + "Peak,Peak,xAI,current,\nLine,Line,Google,current,\n")
        order = [row["model"] for row in sections(run("report", "--data", str(target)).stdout).get("candidates", [])]
        # Line's knee scores about the same as Peak's for twenty times the cost, so Peak goes first.
        check("Peak" in order and "Line" in order and order.index("Peak") < order.index("Line"),
              f"a setting that costs far more for one more point should be listed after the cheaper one: {order}")
        # A rationed model stays eligible for Executor (hard) but is excluded from Executor (routine) and Captain.
        chart.write_text(chart.read_text().replace('"OpenAI": {"rationed": []', '"OpenAI": {"rationed": ["Gamma"]'))
        rationed_rows = sections(run("report", "--data", str(target)).stdout).get("rows", [])
        check(("OpenAI", "Gamma") in [(r["provider"], r["model"]) for r in rationed_rows if r["role"] == "Executor (hard)"],
              f"a rationed model should remain eligible for Executor (hard): {rationed_rows}")
        check(("OpenAI", "Solo") in [(r["provider"], r["model"]) for r in rationed_rows if r["role"] == "Captain"],
              f"a rationed model should be excluded from Captain: {rationed_rows}")
        chart.write_text(chart.read_text().replace('"OpenAI": {"rationed": ["Gamma"]', '"OpenAI": {"rationed": ["Nobody"]'))
        check(run("report", "--data", str(target)).returncode != 0, "a rationed model chart.json does not list should be refused")
        chart.write_text(chart.read_text().replace('"OpenAI": {"rationed": ["Nobody"]', '"OpenAI": {"rationed": []'))

    # The simplified data-driven row logic, piece by piece, on direct calls into the script.
    ev = _load_evidence()
    C = ev.Combined
    R = ev.Result

    def S(model: str, effort: str, *suites: tuple[str, float, float]):
        """A setting priced on the named suites as (suite, score, cost); its combined figures are placeholders."""
        return C(model, effort, 50.0, 1.0, len(suites), tuple(suites))

    def vendor(name, models, rationed=()):
        return {"rationed": list(rationed), "colour": "#000000"}, [
            {"model": m, "provider": name, "status": "current"} for m in models]

    # Rationed flagship wins Executor (hard) over lower-quality unrationed sibling,
    # while being excluded from Executor (routine) and Captain.
    a_v, a_m = vendor("A", ("RationedTop", "Steady"), rationed=("RationedTop",))
    b_v, b_m = vendor("B", ("Cheap", "Strong"))
    data = ev.Data([], [], {}, a_m + b_m, {"A": a_v, "B": b_v})
    rows = [
        C("RationedTop", "medium", 65.0, 2.0, 3, (("s", 65.0, 2.0),)),
        C("Steady", "high", 55.0, 1.5, 3, (("s", 55.0, 1.5),)),
        C("Cheap", "high", 52.0, 0.3, 3, (("s", 52.0, 0.3),)),
        C("Strong", "xhigh", 62.0, 1.8, 3, (("s", 62.0, 1.8),)),
    ]
    by_role: dict[str, list[tuple[str, str, float]]] = {}
    for role, pick, score in ev.vendor_rows(data, rows):
        by_role.setdefault(role, []).append((pick.model, pick.effort, score))
    check([m for m, _, _ in by_role.get("Executor (hard)", [])] == ["RationedTop", "Strong"],
          f"Executor (hard) should allow rationed models and rank by combined quality: {by_role}")
    check([m for m, _, _ in by_role.get("Executor (routine)", [])] == ["Cheap", "Steady"],
          f"Executor (routine) should exclude rationed models and rank by value order: {by_role}")
    check([m for m, _, _ in by_role.get("Captain", [])] == ["Strong", "Steady"],
          f"Captain should exclude rationed models and rank unrationed models: {by_role}")

    # Captain combines Base quality with captain_suites (strict (suite, model, effort) match)
    # and gracefully averages available z-scores when a model is missing a captain_suite.
    c_results = [
        R("Briefcase", "1.0", "Steady", "high", 1700.0, None, None, "2026-01-01"),
        R("Briefcase", "1.0", "Strong", "xhigh", 1500.0, None, None, "2026-01-01"),
        R("Briefcase", "1.0", "Cheap", "high", 1400.0, None, None, "2026-01-01"),
        # Wrong effort must NOT match strict (suite, model, effort).
        R("NonHalluc", "1.0", "Strong", "low", 99.0, None, None, "2026-01-01"),
        R("NonHalluc", "1.0", "Steady", "high", 90.0, None, None, "2026-01-01"),
        R("NonHalluc", "1.0", "Strong", "xhigh", 40.0, None, None, "2026-01-01"),
        # Cheap is intentionally missing from NonHalluc.
    ]
    cap_data = ev.Data(
        c_results, c_results, {"Briefcase": False, "NonHalluc": False},
        a_m + b_m, {"A": a_v, "B": b_v},
        captain_suites=["Briefcase", "NonHalluc"],
    )
    cap_rows = [(pick.model, round(score, 1)) for role, pick, score in ev.vendor_rows(cap_data, rows) if role == "Captain"]
    check([m for m, _ in cap_rows] == ["Steady", "Strong"] and cap_rows[0][1] > cap_rows[1][1],
          f"Captain composite should combine Base + captain_suites at best-value effort: {cap_rows}")

    # Edge cases: len(unrat) == 1, pstdev == 0, empty captain_suites, and all-rationed provider.
    one_v, one_m = vendor("One", ("Solo",))
    one_data = ev.Data([], [], {"Briefcase": False}, one_m, {"One": one_v}, captain_suites=["Briefcase"])
    one_cap = [(pick.model, score) for role, pick, score in ev.vendor_rows(one_data, [C("Solo", "high", 55.0, 1.0, 1)]) if role == "Captain"]
    check(one_cap == [("Solo", 55.0)], f"single unrationed model should fall back to Base quality without error: {one_cap}")

    flat_a, flat_am = vendor("A", ("M1",))
    flat_b, flat_bm = vendor("B", ("M2",))
    flat_res = [
        R("Briefcase", "1.0", "M1", "high", 1500.0, None, None, "2026-01-01"),
        R("Briefcase", "1.0", "M2", "high", 1500.0, None, None, "2026-01-01"),
    ]
    flat_data = ev.Data(flat_res, flat_res, {"Briefcase": False}, flat_am + flat_bm, {"A": flat_a, "B": flat_b}, captain_suites=["Briefcase"])
    flat_combined = [C("M1", "high", 50.0, 1.0, 1), C("M2", "high", 50.0, 2.0, 1)]
    flat_cap = [(pick.model, score) for role, pick, score in ev.vendor_rows(flat_data, flat_combined) if role == "Captain"]
    check(flat_cap == [("M1", 50.0), ("M2", 50.0)], f"zero-spread Base and captain_suites should fall back cleanly without ZeroDivisionError: {flat_cap}")
    flat_scores = ev.captain_scores(flat_data, flat_combined)
    check(all(item.inputs_present == 1 and item.inputs_total == 2 for item in flat_scores),
          f"zero-spread skipped captain_suite should not inflate inputs_present: {flat_scores}")
    one_match_res = [R("Briefcase", "1.0", "M1", "high", 1600.0, None, None, "2026-01-01")]
    one_match_data = ev.Data(one_match_res, one_match_res, {"Briefcase": False}, flat_am + flat_bm, {"A": flat_a, "B": flat_b}, captain_suites=["Briefcase"])
    one_match_scores = ev.captain_scores(one_match_data, [C("M1", "high", 60.0, 1.0, 1), C("M2", "high", 50.0, 2.0, 1)])
    check(all(item.inputs_present == 1 and item.inputs_total == 2 for item in one_match_scores),
          f"single-match skipped captain_suite should not inflate inputs_present: {one_match_scores}")

    empty_v, empty_m = vendor("OnlyRat", ("Rat",), rationed=("Rat",))
    skipped_list: list[str] = []
    empty_data = ev.Data([], [], {}, empty_m, {"OnlyRat": empty_v}, captain_suites=[])
    empty_rows = ev.vendor_rows(empty_data, [C("Rat", "high", 60.0, 1.0, 1)], skipped=skipped_list)
    check([role for role, _, _ in empty_rows] == ["Executor (hard)"] and len(skipped_list) == 2,
          f"provider with only rationed models should appear only in Executor (hard) and record skipped: {empty_rows}, {skipped_list}")
    # The order follows value on shared suites. B scores 2% more than A for 4% more cost, well inside
    # 5% per 1%, so it goes first; C scores 4% more than A for 25% more cost, so both go ahead of it.
    a, b, c = S("A", "low", ("s", 50, 1.0)), S("B", "low", ("s", 51, 1.04)), S("C", "low", ("s", 52, 1.25))
    check([x.model for x in ev.order([c, b, a])] == ["B", "A", "C"], f"settings should be listed in value order: {[x.model for x in ev.order([c, b, a])]}")
    # X beats Y on t, Y beats Z on u, and Z beats X on s: a cycle, where each beats one other.
    x = S("X", "low", ("s", 50, 1.0), ("t", 60, 1.0))
    y = S("Y", "low", ("t", 50, 1.0), ("u", 60, 1.0))
    z = S("Z", "low", ("u", 50, 1.0), ("s", 60, 1.0))
    check([p.model for p in ev.order([z, y, x])] == ["X", "Y", "Z"],
          "a cycle should be broken by the most wins, then by model name, never by a standardized score")
    check(not charting_moves(ev.order([x, y, z]), ev.order([x, z]), "Y"),
          "a circle's order may change with the charted set, so the independence check should hold only its efforts")
    check(charting_moves(ev.order([x, y]), ev.order([y]) + [x], "Z"),
          "without a circle, the independence check should still catch a changed order")
    lone = [S("P", "low", ("s", 50, 1.0)), S("O", "low", ("t", 90, 0.1))]
    check([p.model for p in ev.order(lone)] == ["O", "P"], "settings with no shared suite should still all be listed")
    # 10% more quality is worth up to 1.1 ** 5, about 61% more cost: a step just inside is taken, one just past is not.
    failed = [S("K", "low", ("s", 50, 1.0), ("t", 0, 1.0)), S("K", "medium", ("s", 40, 1.0), ("t", 50, 1.0))]
    check(ev.best_value_effort(failed) == "medium", "a zero score should count as the worst result on its suite, not as a missing one")
    split = [S("K", "low", ("s", 0, 1.0), ("t", 50, 1.0)), S("K", "medium", ("s", 50, 1.0), ("t", 0, 1.0))]
    check(ev.value_gain(*split) is None, "two settings that each scored zero on a suite the other passed should get no verdict")
    check(ev.best_value_effort([S("K", "low", ("s", 50, 1.0)), S("K", "medium", ("s", 55, 1.64))]) == "low", "a step costing just over 1.1 ** 5 should not be taken")
    check(ev.best_value_effort([S("K", "low", ("s", 50, 1.0)), S("K", "medium", ("s", 55, 1.58))]) == "medium", "a step costing just under 1.1 ** 5 should be taken")
    check(ev.best_value_effort([S("K", "low", ("s", 50, 1.0)), S("K", "medium", ("s", 50, 1.0)), S("K", "high", ("s", 55, 1.35))]) == "high",
          "two efforts at the same point should not stop the climb or crash it")
    # One best effort, not a step-by-step stop: medium is a poor step, but high is better value than both.
    climb = [S("K", "low", ("s", 50, 1.0)), S("K", "medium", ("s", 51, 1.3)), S("K", "high", ("s", 70, 2.0))]
    check(ev.best_value_effort(climb) == "high", "a poor middle step should not hide a higher effort that is better value than every other")
    # Efforts on different suites: medium beats low on s, low beats high on u, and medium and high share none.
    # Low and medium tie on one win each, and the tie goes to the cheaper one.
    split = [S("K", "low", ("s", 50, 1.0), ("u", 50, 1.0)), S("K", "medium", ("s", 60, 1.2)), S("K", "high", ("u", 40, 2.0))]
    check(ev.best_value_effort(split) == "low", "with no effort beating all others, the most wins should decide, and a tie the cheaper effort")
    split[1] = S("K", "medium", ("s", 60, 0.9))
    check(ev.best_value_effort(split) == "medium", "a tie on wins should go to the cheaper effort")
    # Inputs that used to crash now stop with an ERROR line.
    for name, mutate, says in (
        ("an empty recommendations file", lambda d: (d / "recommendations.csv").write_text(",".join(ev.RECOMMENDATION_COLUMNS) + "\n"), "no picks"),
        ("a bad review date", lambda d: (d / "recommendations.csv").write_text((d / "recommendations.csv").read_text().replace("2026-01-02", "not-a-date", 1)), "reviewed"),
        ("a compact review date", lambda d: (d / "recommendations.csv").write_text((d / "recommendations.csv").read_text().replace("2026-01-02", "20260102", 1)), "reviewed"),
        ("a duplicate choice", lambda d: (d / "recommendations.csv").write_text((d / "recommendations.csv").read_text().replace("Executor (hard),2,", "Executor (hard),1,", 1)), "twice"),
        ("an unknown provider", lambda d: (d / "recommendations.csv").write_text((d / "recommendations.csv").read_text().replace("Executor (hard),2,OpenAI", "Executor (hard),2,Nobody", 1)), "provider"),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "data"
            shutil.copytree(SYNTHETIC, target)
            mutate(target)
            out = run("charts", "--data", str(target), "--out", str(Path(tmp) / "out"))
            check(out.returncode == 2 and out.stdout.startswith("ERROR ") and says in out.stdout and "Traceback" not in out.stderr,
                  f"{name} should stop with an ERROR line: {out.stdout}{out.stderr[-200:]}")
    # Python 3.11 and later parse 20260301 and 2026-W10-1 too; the reads compare dates as text, so only YYYY-MM-DD is safe.
    for as_of in ("2026-1-5", "20260301", "2026-W10-1"):
        out = run("report", "--data", str(SYNTHETIC), "--as-of", as_of)
        check(out.returncode == 2 and out.stdout.startswith("ERROR "), f"--as-of should refuse {as_of}, which is not YYYY-MM-DD: {out.stdout[:200]}")

    # A suite may name a model differently; models.csv joins the two.
    check(find(combined, model="Thrift", effort="low").get("suites") == "2 of 3",
          "an aliased model name should count as the same model")

    again = run("report", "--data", str(SYNTHETIC))
    check(again.stdout == result.stdout, "two runs on the same data differ")

    # A setting's score averages only the suites that tested that setting, so a
    # suite that tested a model at one effort moves that effort and no other.
    def beta(data: Path) -> dict[str, float]:
        rows = sections(run("report", "--data", str(data)).stdout).get("combined", [])
        return {row["effort"]: float(row["combined_quality"]) for row in rows if row["model"] == "Beta"}

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "data"
        shutil.copytree(SYNTHETIC, target)
        with (target / "results.csv").open("a") as handle:
            handle.write("Elm,4.0,Beta,high,45,,2.00,,2026-01-01,https://example.com/elm\n")
        before, after = beta(SYNTHETIC), beta(target)
        shifts = {effort: round(after[effort] - before[effort], 1) for effort in before}
        check(shifts["low"] == 0 and shifts["medium"] == 0 and abs(shifts["high"]) >= 0.5,
              f"a one-effort suite should move only the effort it tested: {shifts}")


def check_validation() -> None:
    def duplicate(target: Path) -> None:
        path = target / "results.csv"
        lines = path.read_text().splitlines()
        path.write_text("\n".join(lines + [lines[1]]) + "\n")

    def drop_column(target: Path) -> None:
        path = target / "results.csv"
        path.write_text(path.read_text().replace(",cost_usd,", ",price,", 1))

    def bad_cost(target: Path) -> None:
        path = target / "results.csv"
        path.write_text(path.read_text().replace(",0.60,", ",sixty cents,", 1))

    def unknown_suite(target: Path) -> None:
        path = target / "results.csv"
        path.write_text(path.read_text() + "Dogwood,1.0,Alpha,low,50,,1.00,,2026-01-01,https://example.com/d\n")

    def out_of_range(target: Path) -> None:
        path = target / "results.csv"
        path.write_text(path.read_text().replace("Birch,2.0,Alpha,low,70,", "Birch,2.0,Alpha,low,170,", 1))

    def swap(name: str, old: str, new: str):
        def mutate(target: Path) -> None:
            path = target / name
            text = path.read_text()
            if old not in text:
                failures.append(f"fixture no longer contains {old!r} in {name}")
            path.write_text(text.replace(old, new, 1))
        return mutate

    def rows(*lines: str):
        def mutate(target: Path) -> None:
            header = (target / "results.csv").read_text().splitlines()[0]
            (target / "results.csv").write_text("\n".join([header, *lines]) + "\n")
        return mutate

    def no_base(target: Path) -> None:
        path = target / "chart.json"
        path.write_text(path.read_text().replace('"base": true', '"base": false'))

    tail = ",,1.00,,2026-01-01,https://example.com/x"
    for name, mutate, word in (
        ("duplicate row", duplicate, "duplicate"),
        ("missing column", drop_column, "cost_usd"),
        ("non-numeric cost", bad_cost, "cost_usd"),
        ("suite missing from chart.json", unknown_suite, "Dogwood"),
        ("base score out of range", out_of_range, "170"),
        ("short row", swap("results.csv", "Cedar,3.0,Alpha,high", "Alder,1.0\nCedar,3.0,Alpha,high"), "columns"),
        ("date that is not YYYY-MM-DD", swap("results.csv", ",2026-01-01,", ",next tuesday,"), "date_read"),
        ("ten-character week date", swap("results.csv", ",2026-01-01,", ",2026-W01-4,"), "date_read"),
        ("unknown effort", swap("results.csv", "Alder,1.0,Alpha,low,", "Alder,1.0,Alpha,ultra,"), "ultra"),
        ("zero cost", swap("results.csv", ",0.60,", ",0,"), "cost_usd"),
        ("unknown model status", swap("chart.json", '"status": "superseded"', '"status": "retired"'), "status"),
        ("model with no provider", swap("chart.json", '"provider": "Anthropic", ', ""), "provider"),
        ("role-inputs.csv missing a column", swap("role-inputs.csv", ",says", ",notes"), "says"),
        ("no base suite", no_base, "base suite"),
        ("frontier top of zero", swap("chart.json", '"top": 4', '"top": 0'), "frontier top"),
        ("frontier top given as true", swap("chart.json", '"top": 4', '"top": true'), "frontier top"),
        ("aliases still in chart.json", swap("chart.json", '"suites": {', '"aliases": {"Thrift Mini": "Thrift"},\n  "suites": {'), "models.csv"),
        ("superseded list still in chart.json", swap("chart.json", '"min_suites": 2}', '"min_suites": 2, "superseded": ["Twin"]}'), "models.csv"),
        ("another name pointing at a model with no row", swap("models.csv", "Thrift Mini,Thrift,", "Thrift Mini,Thrifty,"), "no row of its own"),
        ("another name carrying its own maker", swap("models.csv", "Thrift Mini,Thrift,,,", "Thrift Mini,Thrift,Example,current,"), "leave its maker"),
        ("a name listed twice", swap("models.csv", "Twin,Twin,", "Thrift,Twin,"), "listed twice"),
        ("a model with a bad status", swap("models.csv", "Twin,Twin,Example,superseded", "Twin,Twin,Example,retired"), "status"),
        ("a maker that disagrees with chart.json", swap("models.csv", "Alpha,Alpha,Anthropic", "Alpha,Alpha,OpenAI"), "maker"),
        ("a routed model marked superseded", swap("models.csv", "Alpha,Alpha,Anthropic,current", "Alpha,Alpha,Anthropic,superseded"), "superseded"),
        ("a chart.json model with no models.csv row", swap("models.csv", "Solo,Solo,OpenAI,current,\n", ""), "its own row"),
        ("statuses that disagree", swap("models.csv", "Beta,Beta,OpenAI,superseded", "Beta,Beta,OpenAI,current"), "superseded"),
        ("an effort label mapped to no effort", swap("efforts.csv", "na,none,", "na,ultra,"), "efforts.csv"),
        ("retired everyday vendor key", swap("chart.json", '"Anthropic": {"rationed": []', '"Anthropic": {"everyday": "Alpha", "rationed": []'), "everyday"),
        ("retired flagship vendor key", swap("chart.json", '"Anthropic": {"rationed": []', '"Anthropic": {"flagship": "Alpha", "rationed": []'), "flagship"),
        ("duplicate captain_suites entry", swap("chart.json", '"captain_suites": ["Cedar"]', '"captain_suites": ["Cedar", "Cedar"]'), "twice"),
        ("unknown captain_suites entry", swap("chart.json", '"captain_suites": ["Cedar"]', '"captain_suites": ["Dogwood"]'), "Dogwood"),
        ("preference source missing from chart.json", swap("chart.json", '["Fir", "Gorse"]', '["Fir", "Dogwood"]'), "Dogwood"),
        ("preference source with one current model", swap("results.csv", "Gorse,1.0,Gamma,high,90", "Gorse,1.0,Beta,high,90"), "at least two"),
        ("a suite with fewer than three current-model settings",
         rows("Alder,1.0,Alpha,low,40" + tail, "Alder,1.0,Alpha,high,60" + tail, "Alder,1.0,Beta,low,50" + tail,
              "Birch,2.0,Alpha,low,70" + tail, "Elm,4.0,Alpha,low,10" + tail), "fewer than three"),
        ("a suite whose current-model settings all score the same",
         rows("Alder,1.0,Alpha,low,40" + tail, "Alder,1.0,Alpha,medium,50" + tail, "Alder,1.0,Alpha,high,60" + tail,
              "Birch,2.0,Alpha,low,50" + tail, "Birch,2.0,Alpha,medium,50" + tail, "Birch,2.0,Alpha,high,50" + tail,
              "Elm,4.0,Alpha,low,10" + tail, "Elm,4.0,Alpha,medium,20" + tail, "Elm,4.0,Alpha,high,30" + tail), "Birch"),
    ):
        result = broken_copy(mutate)
        first = result.stdout.splitlines()[0] if result.stdout else ""
        check(result.returncode != 0, f"{name}: expected a non-zero exit")
        check(first.startswith("ERROR ") and word in first, f"{name}: line 1 should name the problem: {first!r}")


def check_import() -> None:
    sources = HERE / "sources"
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "data"
        shutil.copytree(SYNTHETIC, target)
        chart = target / "chart.json"
        chart.write_text(chart.read_text().replace(
            '"Cedar": {"base": false}',
            '"Cedar": {"base": false}, "FrontierCode": {"base": false}, "VulcanBench": {"base": false}'))
        results = target / "results.csv"
        before = results.read_text().splitlines()

        def imported(fmt: str, name: str) -> subprocess.CompletedProcess[str]:
            return run("import", "--data", str(target), "--format", fmt, "--file", str(sources / name),
                       "--version", "9.9", "--date", "2026-02-02", "--url", f"https://example.com/{fmt}")

        first = imported("frontiercode", "frontiercode-sample.json")
        check(first.returncode == 0 and first.stdout.startswith("OK "), f"FrontierCode import failed: {first.stdout}{first.stderr}")
        lines = results.read_text().splitlines()
        check("FrontierCode,9.9,Alpha,low,40.00,50.00,1.5,,2026-02-02,https://example.com/frontiercode" in lines,
              "FrontierCode row did not convert fractions to percents or drop the Claude prefix")
        check("FrontierCode,9.9,Alpha,xhigh,61.25,75.00,6.25,,2026-02-02,https://example.com/frontiercode" in lines,
              "FrontierCode xhigh row missing")
        check(any(line.startswith("FrontierCode,9.9,Delta,none,8.00,") for line in lines),
              "a model with no effort setting should import at effort none")

        second = imported("vulcanbench", "vulcanbench-sample.csv")
        check(second.returncode == 0, f"VulcanBench import failed: {second.stdout}{second.stderr}")
        lines = results.read_text().splitlines()
        check("VulcanBench,9.9,Alpha,xhigh,91.50,100.00,4.989512,14.25,2026-02-02,https://example.com/vulcanbench" in lines,
              "VulcanBench extra-high should land on xhigh with pass rate from tasks passed")
        check("VulcanBench,9.9,Beta,high,80.25,75.00,,5.5,2026-02-02,https://example.com/vulcanbench" in lines,
              "a VulcanBench row with no cost should import with cost empty")

        # Any other source is transcribed to a plain table and imported under its suite name.
        table = run("import", "--data", str(target), "--format", "table", "--suite", "Cedar",
                    "--file", str(sources / "table-sample.csv"), "--version", "1.1", "--date", "2026-02-03",
                    "--url", "https://example.com/cedar")
        check(table.returncode == 0, f"table import failed: {table.stdout}{table.stderr}")
        lines = results.read_text().splitlines()
        check("Cedar,1.1,Alpha,xhigh,61.50,,8.52,,2026-02-03,https://example.com/cedar" in lines,
              "a table row should import with the same name and effort cleanup as the other formats")
        check("Cedar,1.1,Beta,high,40.00,50.00,1.25,3.5,2026-02-03,https://example.com/cedar" in lines,
              "a table row should keep its pass rate, cost, and minutes")

        # results.csv is append-only: a new read is added after the rows already there, and the report uses the latest.
        check(lines[: len(before)] == before, "an import should leave every earlier row where it was")
        latest = [row["score"] for row in sections(run("report", "--data", str(target)).stdout).get("suite figures", []) if row["suite"] == "Cedar"]
        check(sorted(latest) == ["40.00", "61.50"], f"the report should use only a suite's latest read: {latest}")
        earlier = run("report", "--data", str(target), "--as-of", "2026-01-15")
        cedar = [row["score"] for row in sections(earlier.stdout).get("suite figures", []) if row["suite"] == "Cedar"]
        check(cedar == ["1500.00"], f"--as-of should report what had been read by that date: {cedar}")
        check(run("report", "--data", str(target), "--as-of", "2025-01-01").returncode != 0, "--as-of before the first read should be refused")
        same_day = [row["score"] for row in sections(run("report", "--data", str(target), "--as-of", "2026-02-03").stdout).get("suite figures", [])
                    if row["suite"] == "Cedar"]
        check(sorted(same_day) == ["40.00", "61.50"], f"--as-of should include a read made on that date: {same_day}")

        # The changes command compares each suite's latest read with the one before it.
        moved = Path(tmp) / "moved.csv"
        moved.write_text((sources / "table-sample.csv").read_text().replace("Beta,high,40,50,1.25,3.5", "Beta,high,45,50,1.5,3.5\nGamma,low,10,,0.5,"))
        third = run("import", "--data", str(target), "--format", "table", "--suite", "Cedar", "--file", str(moved),
                    "--version", "1.1", "--date", "2026-02-10", "--url", "https://example.com/cedar")
        check(third.returncode == 0, f"a later read failed to import: {third.stdout}")
        changes = run("changes", "--data", str(target))
        check(changes.returncode == 0 and changes.stdout.startswith("OK "), f"changes failed: {changes.stdout}{changes.stderr}")
        rows = [row for row in sections(changes.stdout).get("changes", []) if row["suite"] == "Cedar"]
        beta = find(rows, model="Beta", effort="high")
        check((beta.get("change"), beta.get("score_before"), beta.get("score_after"), beta.get("cost_before"), beta.get("cost_after"))
              == ("changed", "40.00", "45.00", "1.250", "1.500"), f"a moved score should be reported with both values: {beta}")
        check(find(rows, model="Gamma", effort="low").get("change") == "added", "a setting new in the latest read should be reported as added")
        check(not any(row["model"] == "Alpha" for row in rows), "a setting that did not move should not be reported")
        check((beta.get("read_before"), beta.get("read_after")) == ("2026-02-03", "2026-02-10"), "changes should name the two reads it compared")
        rerun = run("import", "--data", str(target), "--format", "table", "--suite", "Cedar",
                    "--file", str(sources / "table-sample.csv"), "--version", "1.1", "--date", "2026-02-10", "--url", "https://example.com/cedar")
        kept = results.read_text().splitlines()
        check(rerun.returncode == 0 and not any(line.startswith("Cedar,1.1,Gamma,") for line in kept)
              and sum(line.startswith("Cedar,1.1,Beta,high,") for line in kept) == 2,
              "importing again on the same date should replace that day's read and nothing else")
        lines = results.read_text().splitlines()
        unnamed = run("import", "--data", str(target), "--format", "table", "--file", str(sources / "table-sample.csv"),
                      "--version", "1.1", "--date", "2026-02-03", "--url", "https://example.com/cedar")
        check(unnamed.returncode != 0 and unnamed.stdout.startswith("ERROR "), "a table import with no suite name should be refused")

        snapshot = results.read_text()
        again = imported("vulcanbench", "vulcanbench-sample.csv")
        check(again.returncode == 0 and results.read_text() == snapshot, "importing the same file twice changed the results")

        report = run("report", "--data", str(target))
        check(report.returncode == 0, f"report failed after import: {report.stdout}")

        # A file that parses but holds an effort the loader rejects must not be written.
        invalid = Path(tmp) / "invalid.json"
        invalid.write_text((sources / "frontiercode-sample.json").read_text().replace('"xhigh"', '"ultra"'))
        refused = run("import", "--data", str(target), "--format", "frontiercode", "--file", str(invalid),
                      "--version", "9.9", "--date", "2026-02-02", "--url", "https://example.com/x")
        check(refused.returncode != 0 and refused.stdout.startswith("ERROR ") and "ultra" in refused.stdout and "efforts.csv" in refused.stdout,
              f"an import with an effort label efforts.csv doesn't map should be refused and say so: {refused.stdout}")
        check(results.read_text() == snapshot, "an import that failed validation changed the results file")
        undated = run("import", "--data", str(target), "--format", "vulcanbench", "--file", str(sources / "vulcanbench-sample.csv"),
                      "--version", "9.9", "--date", "next tuesday", "--url", "https://example.com/x")
        check(undated.returncode != 0 and results.read_text() == snapshot, "an import with a malformed date should be refused")

        # Every label must have its own row, even one already spelled like an effort.
        labels = target / "efforts.csv"
        kept_labels = labels.read_text()
        labels.write_text("".join(line for line in kept_labels.splitlines(keepends=True) if not line.startswith("high,")))
        unmapped = run("import", "--data", str(target), "--format", "table", "--suite", "Cedar",
                       "--file", str(sources / "table-sample.csv"), "--version", "1.1", "--date", "2026-02-04", "--url", "https://example.com/cedar")
        check(unmapped.returncode != 0 and "efforts.csv" in unmapped.stdout and "'high'" in unmapped.stdout,
              f"a label efforts.csv has no row for should stop the import, even one spelled like an effort: {unmapped.stdout}")
        check(results.read_text() == snapshot, "an import stopped on an unmapped label changed the results file")
        labels.write_text(kept_labels)

        bad = Path(tmp) / "bad.json"
        bad.write_text('{"unexpected": true}')
        broken = run("import", "--data", str(target), "--format", "frontiercode", "--file", str(bad),
                     "--version", "9.9", "--date", "2026-02-02", "--url", "https://example.com/x")
        check(broken.returncode != 0 and broken.stdout.startswith("ERROR "), f"unknown source shape accepted: {broken.stdout}")
        check(results.read_text() == snapshot, "a failed import changed the results file")


SVG = "{http://www.w3.org/2000/svg}"
NAVY = "#042458"
CHARTS = ("routing-base.svg", "routing-frontier.svg", "routing-table.svg")


def check_frontier_rules() -> None:
    """Rank the frontier field by every scored effort, and keep every setting that ties a frontier setting exactly."""
    evidence = _load_evidence()
    data = evidence.load(SYNTHETIC)
    point = evidence.Combined
    data.frontier["top"] = 1
    # Line's best score is at an effort no suite prices; it still outranks Peak.
    field, _ = evidence.frontier_field(data, [point("Line", "low", 40, 1.0, 2), point("Line", "max", 90, None, 2),
                                              point("Peak", "high", 60, 1.0, 2)])
    check([line.model for line in field] == ["Line"], f"the field should rank models by every scored effort, priced or not: {[line.model for line in field]}")
    data.frontier["top"] = 2
    _, edge = evidence.frontier_field(data, [point("Peak", "high", 60, 1.0, 2), point("Line", "high", 60, 1.0, 2)])
    check(sorted(p.model for p in edge) == ["Line", "Peak"], f"two settings at the same cost and score should both sit on the frontier: {edge}")


def check_charts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        first, second = Path(tmp) / "one", Path(tmp) / "two"
        for out in (first, second):
            result = run("charts", "--data", str(SYNTHETIC), "--out", str(out))
            check(result.returncode == 0 and result.stdout.startswith("OK "), f"charts failed: {result.stdout}{result.stderr}")
        for name in CHARTS:
            if not (first / name).is_file():
                failures.append(f"charts did not write {name}")
                return
            check((first / name).read_bytes() == (second / name).read_bytes(), f"two runs wrote different {name}")

        headline = ElementTree.parse(first / "routing-base.svg").getroot()
        words = " ".join("".join(el.itertext()) for el in headline.iter(f"{SVG}text"))
        check("Relative cost" in words and "$" not in words, "the combined chart should use relative cost, not dollars")
        check("Suites: Alder" in words and "Birch" in words and "Elm" in words, "the footnote should list the base suites")

        # recommendations.csv is drawn as a shareable figure of the recommendations.
        table_root = ElementTree.parse(first / "routing-table.svg").getroot()
        table = " ".join("".join(el.itertext()) for el in table_root.iter(f"{SVG}text"))
        for want in ("Captain", "Executor (hard)", "Executor (routine)", "Design/taste", "Writing", "Claude Alpha 1.2", "GPT-9.1 Gamma", "2026-01-02",
                     "Maintainer's judgment overriding the benchmark method (see ROUTING.md)"):
            check(want in table, f"the table figure should show {want!r}: {table[:300]}")
        check("my judgment" not in table.lower(), f"the table figure footnote should not rely on first-person 'my judgment': {table[-200:]}")
        check(table.count("*") >= 2, "a judged cell should carry its asterisk, and the key should explain it")
        role_labels = ["".join(el.itertext()) for el in table_root.iter(f"{SVG}text")
                       if el.get("x") == "40.0" and el.get("font-size") == "20"]
        check(len(role_labels) == 5, f"routing-table.svg should draw all 5 roles: {role_labels}")
        # recommendation_drift catches unmarked model or effort mismatches on Captain, Executor (hard), Executor (routine), and Writing.
        check(recommendation_drift(SYNTHETIC) == [], f"synthetic recommendations should pass drift check: {recommendation_drift(SYNTHETIC)}")
        for drift_role in ("Captain", "Executor (hard)", "Executor (routine)", "Writing"):
            with tempfile.TemporaryDirectory() as drift_tmp:
                drift_dir = Path(drift_tmp) / "data"
                shutil.copytree(SYNTHETIC, drift_dir)
                drift_csv = drift_dir / "recommendations.csv"
                with drift_csv.open(newline="", encoding="utf-8") as handle:
                    drift_rows = list(csv.DictReader(handle))
                target_row = next(r for r in drift_rows if r["role"] == drift_role)
                target_row["judgment"] = ""
                target_row["effort"] = "low" if target_row["effort"] == "max" else "max"
                with drift_csv.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(drift_rows[0]))
                    writer.writeheader()
                    writer.writerows(drift_rows)
                drift_problems = recommendation_drift(drift_dir)
                check(any(drift_role in problem for problem in drift_problems),
                      f"recommendation_drift missed an unmarked mismatch on {drift_role}: {drift_problems}")
        lines = {el.get("data-model", ""): el for el in headline.iter(f"{SVG}polyline") if el.get("class") == "series"}
        check(set(lines) == {"Alpha", "Gamma", "Solo", "Beta"}, f"headline should draw the listed models only: {sorted(lines)}")
        check(lines["Solo"].get("data-suites") == "1" and lines["Alpha"].get("data-suites") == "3",
              "each line should say how many suites tested its model")
        text = words
        check("Solo (1)" in text and "Alpha (3)" in text and "suites that tested" in text,
              "each line label should count the suites that tested the model, and the footer should say so")
        check("2026-01-01" in text, "the chart should state the date its data was read")

        # Each provider's lines use the color chart.json gives it, and each knee ring takes its own line's color.
        inks = {el.get("data-model"): el.get("stroke") for el in headline.iter(f"{SVG}polyline") if el.get("class") == "series"}
        check(inks.get("Alpha") == "#C15F3C" and inks.get("Gamma") == "#10A37F",
              f"lines should use each provider's color from chart.json: {inks}")
        rings = {el.get("data-model"): el.get("stroke") for el in headline.iter(f"{SVG}circle") if el.get("class") == "knee"}
        check(bool(rings) and all(rings[model] == inks[model] for model in rings), f"knee rings should match their line's color: {rings}")
        keys = [el.get("stroke") for el in headline.iter(f"{SVG}circle") if el.get("class") == "key-knee"]
        check(keys == [NAVY], f"the key's best-value mark should be navy: {keys}")
        ring_models = [el.get("data-model", "") for el in headline.iter(f"{SVG}circle") if el.get("class") == "knee"]
        check(sorted(ring_models) == ["Alpha", "Gamma", "Solo"], f"each current model with a knee gets exactly one ring: {ring_models}")

        labels = [el for el in headline.iter(f"{SVG}text") if el.get("class") == "line-label"]
        check(len(labels) == 4, f"each line should carry one label: {len(labels)}")

        # The frontier chart draws the top models scored by enough suites, leaving out superseded releases,
        # and outlines each setting that no cheaper setting beats.
        field = ElementTree.parse(first / "routing-frontier.svg").getroot()
        lines = {el.get("data-model", ""): el for el in field.iter(f"{SVG}polyline") if el.get("class") == "series"}
        check(set(lines) == {"Gamma", "Alpha", "Line", "Peak"},
              f"the frontier chart should draw the top four current models scored by two suites, without Beta, Twin, Solo or Thrift: {sorted(lines)}")
        check(lines.get("Alpha") is not None and lines["Alpha"].get("stroke") == "#C15F3C" and lines.get("Line") is not None and lines["Line"].get("stroke") == "#47577A",
              "routed models keep their provider's color and other makers are gray")
        edge = [(el.get("data-model"), el.get("data-effort")) for el in field.iter(f"{SVG}circle") if el.get("class") == "frontier"]
        check(edge == [("Peak", "low"), ("Gamma", "low"), ("Gamma", "medium"), ("Peak", "high"), ("Gamma", "high")],
              f"the frontier should run from the cheapest setting through each cheaper-unbeaten one: {edge}")
        check(not any(el.get("class") == "knee" for el in field.iter(f"{SVG}circle")), "the frontier chart marks the frontier, not best-value efforts")
        words = " ".join("".join(el.itertext()) for el in field.iter(f"{SVG}text"))
        check("Not routed here" in words and "Other makers" not in words and "On the frontier" in words,
              "the frontier chart's key should call gray lines models not routed here, not other makers, and name the frontier mark")
        bold = sorted("".join(el.itertext()) for el in field.iter(f"{SVG}text") if el.get("class") == "line-label" and el.get("font-weight") == "600")
        check(bold == ["Gamma (3)", "Peak (2)"], f"the frontier chart should bold the models with a frontier setting, not the routed ones: {bold}")

        # Every generated SVG must expose accessible title/desc markup, use US English, and keep text inside the canvas.
        british = re.compile(r"\b(?:colour\w*|labelled|grey)\b", re.I)
        committed = REPO_ROOT / "docs" / "assets"
        for directory in (first, committed):
            for name in CHARTS:
                root = ElementTree.parse(directory / name).getroot()
                title_el = root.find(f"{SVG}title")
                desc_el = root.find(f"{SVG}desc")
                labelled_by = (root.get("aria-labelledby") or "").split()
                check(root.get("role") == "img", f"{name}: missing role='img'")
                check(title_el is not None and bool((title_el.text or "").strip()) and bool(title_el.get("id")),
                      f"{name}: missing <title> with non-empty text and id")
                check(desc_el is not None and bool((desc_el.text or "").strip()) and bool(desc_el.get("id")),
                      f"{name}: missing <desc> with non-empty text and id")
                if title_el is not None and desc_el is not None:
                    check(labelled_by == [title_el.get("id"), desc_el.get("id")],
                          f"{name}: aria-labelledby {labelled_by!r} should reference title and desc ids")
                all_text = " ".join([
                    (title_el.text or "") if title_el is not None else "",
                    (desc_el.text or "") if desc_el is not None else "",
                    *("".join(el.itertext()) for el in root.iter(f"{SVG}text")),
                ])
                uk_hits = british.findall(all_text)
                check(not uk_hits, f"{name}: found British spelling in SVG text: {uk_hits}")
                width = float(root.get("width") or "1200")
                for el in root.iter(f"{SVG}text"):
                    raw_x = el.get("x")
                    if raw_x is None or el.get("text-anchor") in ("middle", "end"):
                        continue
                    x = float(raw_x)
                    size = float(el.get("font-size") or "12")
                    content = "".join(el.itertext())
                    # 0.56em matches evidence.py's width model; 0.62em on 12px footers covers wide Linux serif fallbacks.
                    factor = 0.62 if size <= 12 else 0.56
                    check(x + factor * size * len(content) <= width - 40,
                          f"{name}: text line risks overflowing {width:g}px canvas: {content!r}")
                if name == "routing-table.svg":
                    bar_xs = sorted({float(_required_attr(el, "x")) for el in root.iter(f"{SVG}rect") if el.get("width") == "4"})
                    dir_role_labels = ["".join(el.itertext()) for el in root.iter(f"{SVG}text")
                                       if el.get("x") == "40.0" and el.get("font-size") == "20"]
                    check(bool(bar_xs), f"{directory.name}/{name}: missing provider color bars")
                    check(bool(dir_role_labels), f"{directory.name}/{name}: missing role labels")
                    if bar_xs:
                        first_bar_x = bar_xs[0]
                        for label in dir_role_labels:
                            right_edge = 40.0 + 0.56 * 20.0 * len(label)
                            check(right_edge < first_bar_x,
                                  f"{directory.name}/{name}: role label {label!r} right edge {right_edge:.1f} collides with first bar at {first_bar_x:.1f}")

        # No label may cover a data point, in any of the charts.
        for name in (chart for chart in CHARTS if chart != "routing-table.svg"):
            root = ElementTree.parse(first / name).getroot()
            points = [(float(_required_attr(el, "data-x")), float(_required_attr(el, "data-y"))) for el in root.iter() if el.get("class") == "point"]
            check(bool(points), f"{name}: no data points found")
            # The key shows one marker for each effort the chart draws, so no effort needs a text label.
            drawn = {el.get("data-effort", "") for el in root.iter() if el.get("class") == "point"}
            keyed = {el.get("data-effort", "") for el in root.iter() if el.get("class") == "key"}
            check(drawn <= keyed, f"{name}: the key is missing efforts {sorted(drawn - keyed)}")
            shapes = {
                el.get("data-effort"): (el.tag, (pts := el.get("points")) is not None and len(pts.split()), el.get("r"), el.get("fill"))
                for el in root.iter() if el.get("class") == "key"
            }
            check(len(set(shapes.values())) == len(shapes), f"{name}: two efforts share a marker shape")
            boxes = []
            for el in root.iter(f"{SVG}text"):
                if el.get("class") != "line-label":
                    continue
                size, text = float(_required_attr(el, "font-size")), "".join(el.itertext())
                wide = 0.54 * size * len(text)
                left = float(_required_attr(el, "x")) - (wide if el.get("text-anchor") == "end" else 0)
                top = float(_required_attr(el, "y")) - size
                covered = [p for p in points if left < p[0] < left + wide and top < p[1] < top + size + 3]
                check(not covered, f"{name}: label {text!r} covers a data point")
                for other in boxes:
                    clash = left < other[2] and other[0] < left + wide and top < other[3] and other[1] < top + size
                    check(not clash, f"{name}: label {text!r} overlaps label {other[4]!r}")
                boxes.append((left, top, left + wide, top + size, text))

    # The committed charts must match what the committed data generates.
    committed = REPO_ROOT / "docs" / "assets"
    for problem in stale_charts(committed):
        failures.append(problem)
    failures.extend(frontier_line_crossings(committed / "routing-frontier.svg"))
    failures.extend(page_alt_text_problems())
    failures.extend(page_names_problems())
    failures.extend(recommendation_drift(REPO_ROOT / "docs" / "routing"))
    failures.extend(packaged_rows_drift(REPO_ROOT / "docs" / "routing" / "recommendations.csv", PACKAGED_ROWS))

    # The packaged-rows gate must fail on a copy that differs and on one that is missing.
    with tempfile.TemporaryDirectory() as tmp:
        source, copy = Path(tmp) / "source.csv", Path(tmp) / "packaged.csv"
        shutil.copy(REPO_ROOT / "docs" / "routing" / "recommendations.csv", source)
        shutil.copy(source, copy)
        check(packaged_rows_drift(source, copy) == [], "the packaged-rows gate should pass an identical copy")
        with copy.open("a") as handle:
            handle.write(" ")
        problems = packaged_rows_drift(source, copy)
        check(any(str(copy) in problem and "differs" in problem for problem in problems),
              f"the packaged-rows gate missed a copy that differs: {problems}")
        copy.unlink()
        problems = packaged_rows_drift(source, copy)
        check(any(str(copy) in problem and "missing" in problem for problem in problems),
              f"the packaged-rows gate missed a missing copy: {problems}")

    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp) / "routing"
        shutil.copytree(REPO_ROOT / "docs" / "routing", data)
        picks = data / "recommendations.csv"
        with picks.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        pick = next(row for row in rows if row["role"] == "Executor (hard)")
        pick["judgment"] = ""
        pick["effort"] = "low" if pick["effort"] == "max" else "max"

        def save() -> None:
            with picks.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

        save()
        problems = recommendation_drift(data)
        check(any(pick["model"] in problem and f"at {pick['effort']}" in problem for problem in problems),
              f"the drift gate missed an Executor (hard) pick at the wrong effort: {problems}")
        pick["judgment"] = "yes"
        save()
        check(recommendation_drift(data) == [], "the drift gate should let a pick marked as judgment differ from the method")
        writing = next(row for row in rows if row["role"] == "Writing")
        writing["judgment"] = ""
        writing["model"] = "Claude Opus 5.5" if "Opus" not in writing["model"] else "Claude Fable 5.2"
        save()
        problems = recommendation_drift(data)
        check(any(writing["model"] in problem for problem in problems),
              f"the drift gate missed a Writing pick that is not the provider's best-scoring model: {problems}")

    # The gate itself must fail on a chart that differs and on one that is missing.
    with tempfile.TemporaryDirectory() as tmp:
        tampered = Path(tmp)
        for name in CHARTS:
            shutil.copy(committed / name, tampered / name)
        with (tampered / CHARTS[0]).open("a") as handle:
            handle.write(" ")
        (tampered / CHARTS[1]).unlink()
        problems = stale_charts(tampered)
        check(any(CHARTS[0] in problem and "differs" in problem for problem in problems),
              f"the stale-chart gate missed a chart that differs: {problems}")
        check(any(CHARTS[1] in problem and "missing" in problem for problem in problems),
              f"the stale-chart gate missed a missing chart: {problems}")
        (tampered / "routing-retired.svg").write_text("<svg/>")
        check(any("routing-retired.svg" in problem and "no longer" in problem for problem in stale_charts(tampered)),
              "the stale-chart gate missed a routing chart the generator no longer writes")

    # A frontier block that no model can meet fails the charts command instead of drawing an empty chart.
    with tempfile.TemporaryDirectory() as tmp:
        data, out = Path(tmp) / "data", Path(tmp) / "out"
        shutil.copytree(SYNTHETIC, data)
        chart = data / "chart.json"
        chart.write_text(chart.read_text().replace('"min_suites": 2', '"min_suites": 9'))
        result = run("charts", "--data", str(data), "--out", str(out))
        first = result.stdout.splitlines()[0] if result.stdout else ""
        check(result.returncode != 0 and first.startswith("ERROR ") and "suite minimum" in first,
              f"an unmeetable frontier suite minimum should fail the charts command: {first!r}")


def charting_moves(full: list, without: list, left_out: str) -> bool:
    """Whether leaving left_out off the chart moved another model's best-value effort or its place in the value order.

    full and without are candidates() lists. When each setting in full beats every setting after it, any subset keeps
    that order, so the whole order must hold. A circle, possible only when suite coverage differs, is broken by most
    wins, which depends on who else is charted; there only the best-value efforts must hold.
    """
    ev = _load_evidence()
    expected = [(row.model, row.effort) for row in full if row.model != left_out]
    actual = [(row.model, row.effort) for row in without]
    if all(ev._beats(a, b) for i, a in enumerate(full) for b in full[i + 1:]):
        return actual != expected
    return sorted(actual) != sorted(expected)


def charting_independence_problems(data_dir: Path) -> list[str]:
    """Charting a model must never move another model's best-value effort or its place in the value order.

    Leaves each charted model out in turn, which also covers adding it, and compares the rest with the full chart.
    """
    ev = _load_evidence()
    data = ev.load(data_dir)

    def candidates(models: list[dict[str, str]]) -> list:
        charted = dataclasses.replace(data, models=models)
        combined, _ = ev.combine(charted)
        return ev.candidates(charted, combined)

    full = candidates(data.models)
    problems = []
    for left_out in data.models:
        without = candidates([entry for entry in data.models if entry is not left_out])
        if charting_moves(full, without, left_out["model"]):
            problems.append(f"{data_dir.name}: charting {left_out['model']} changes the other models' best-value efforts "
                            f"or order: with it {[(r.model, r.effort) for r in full]}, "
                            f"without it {[(r.model, r.effort) for r in without]}")
    return problems


def check_charting_independence() -> None:
    for data_dir in (SYNTHETIC, REPO_ROOT / "docs" / "routing"):
        failures.extend(charting_independence_problems(data_dir))


def page_names_problems() -> list[str]:
    """ROUTING.md's model-name and effort-label tables must match models.csv and efforts.csv, as the report prints them."""
    result = run("report", "--data", str(REPO_ROOT / "docs" / "routing"))
    printed = result.stdout.split("# names\n", 1)
    if result.returncode != 0 or len(printed) < 2:
        return [f"report did not print its names section: {result.stdout[:200]}"]
    want = [line for line in printed[1].strip().splitlines() if line.startswith("|")]
    page = (REPO_ROOT / "ROUTING.md").read_text(encoding="utf-8")
    heading = "### Names and effort labels\n"
    if heading not in page:
        return ["ROUTING.md has no Names and effort labels section"]
    section = page.split(heading, 1)[1].split("\n### ", 1)[0]
    have = [line for line in section.splitlines() if line.startswith("|")]
    if have != want:
        missing = [line for line in want if line not in have]
        stale = [line for line in have if line not in want]
        return [f"ROUTING.md's names tables differ from the report's names section; copy them over. Missing: {missing}; stale: {stale}"]
    return []


def page_alt_text_problems() -> list[str]:
    """The page shows the recommendations only as a figure, so its alt text must carry every pick for readers and agents."""
    page = (REPO_ROOT / "ROUTING.md").read_text(encoding="utf-8")
    found = re.search(r"!\[([^\]]*)\]\(docs/assets/routing-table\.svg\)", page)
    if not found:
        return ["ROUTING.md does not show docs/assets/routing-table.svg"]
    alt = found.group(1)
    problems = []
    if "`" in alt:
        problems.append("the routing-table alt text should not contain raw backticks")
    with (REPO_ROOT / "docs" / "routing" / "recommendations.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            want = f"{row['model']} ({row['model_id']}) at {row['effort']}"
            if want not in alt:
                problems.append(f"the routing-table alt text does not name {want} for {row['role']}")
            if row["reviewed"] not in alt:
                problems.append(f"the routing-table alt text does not give the review date {row['reviewed']}")
    return sorted(set(problems))


def frontier_line_crossings(svg: Path) -> list[str]:
    """No model label may sit on the frontier chart's dashed frontier line, which would run through its text."""
    root = ElementTree.parse(svg).getroot()
    lines = [el for el in root.iter(f"{SVG}polyline") if el.get("class") == "frontier-line"]
    if len(lines) != 1:
        return [f"{svg.name}: expected one frontier line, found {len(lines)}"]
    corners = [tuple(map(float, corner.split(","))) for corner in _required_attr(lines[0], "points").split()]
    path = [(ax + (bx - ax) * i / 200, ay + (by - ay) * i / 200)
            for (ax, ay), (bx, by) in zip(corners, corners[1:]) for i in range(201)]
    problems = []
    for el in root.iter(f"{SVG}text"):
        if el.get("class") != "line-label":
            continue
        size, text = float(_required_attr(el, "font-size")), "".join(el.itertext())
        wide = 0.54 * size * len(text)
        left = float(_required_attr(el, "x")) - (wide if el.get("text-anchor") == "end" else 0)
        base = float(_required_attr(el, "y"))
        if any(left < x < left + wide and base - size < y < base + 3 for x, y in path):
            problems.append(f"{svg.name}: the frontier line crosses label {text!r}")
    return problems


def recommendation_drift(data_dir: Path) -> list[str]:
    """Each pick must be the setting the method computes for its provider.

    The data-driven coding and Captain rows come from the report's rows section
    and the preference rows from its preference section. Role inputs may reorder
    a row, so only the model and effort are compared. A pick marked as judgment
    may name another setting.
    """
    result = run("report", "--data", str(data_dir))
    if result.returncode != 0:
        return [f"report failed on {data_dir}: {result.stdout}{result.stderr}"]
    report = sections(result.stdout)
    computed = {(row["role"], row["provider"]): row for row in report["rows"]}
    computed.update({(row["role"], row["provider"]): row for row in report.get("preference", []) if row["choice"]})
    scored = {row["role"] for row in report.get("rows", [])} | {row["role"] for row in report.get("preference", [])}
    problems = []
    with (data_dir / "recommendations.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["role"] not in scored or row["judgment"] == "yes":
                continue
            want = computed.get((row["role"], row["provider"]))
            if want is None:
                problems.append(f"recommendations.csv lists {row['provider']} for {row['role']}, but the method computes no {row['provider']} pick for that role")
            elif not (row["model"] == want["model"] or row["model"].endswith(" " + want["model"])) or row["effort"] != want["effort"]:
                problems.append(f"recommendations.csv lists {row['model']} at {row['effort']} for {row['role']}, but the method computes {want['model']} at {want['effort']}: "
                                "update the pick, or mark it as judgment and explain it in ROUTING.md")
    return problems


def packaged_rows_drift(source: Path, copy: Path) -> list[str]:
    """repo-captain ships the recommendations as its default routing, so its copy must match the source byte for byte."""
    def shown(path: Path) -> str:
        return str(path.relative_to(REPO_ROOT)) if path.is_relative_to(REPO_ROOT) else str(path)

    fix = f"copy {shown(source)} to {shown(copy)}"
    if not copy.is_file():
        return [f"{shown(copy)} is missing: {fix}"]
    if copy.read_bytes() != source.read_bytes():
        return [f"{shown(copy)} differs from {shown(source)}: {fix}"]
    return []


def stale_charts(charts_dir: Path) -> list[str]:
    """Compare the charts in charts_dir with fresh output from the committed data."""
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        result = run("charts", "--data", str(REPO_ROOT / "docs" / "routing"), "--out", tmp)
        if result.returncode != 0:
            return [f"charts failed on the committed data: {result.stdout}{result.stderr}"]
        written = sorted(path.name for path in Path(tmp).iterdir())
        for name in sorted(path.name for path in charts_dir.glob("routing-*.svg")):
            if name not in written:
                problems.append(f"{name} is in {charts_dir.name} but the charts command no longer writes it: delete it or restore its data")
        for name in written:
            existing, fresh = charts_dir / name, Path(tmp) / name
            if not existing.is_file():
                problems.append(f"{name} is missing from {charts_dir.name}: generate it with the charts command")
            elif existing.read_bytes() != fresh.read_bytes():
                problems.append(f"{name} differs from what the committed data generates: regenerate it with the charts command")
    return problems


def main() -> int:
    check_report()
    check_validation()
    check_import()
    check_frontier_rules()
    check_charts()
    check_charting_independence()
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    print("PASS: routing evidence figures, flags, knees, and validation behave as specified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
