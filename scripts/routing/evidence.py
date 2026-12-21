#!/usr/bin/env python3
"""Compute the figures behind ROUTING.md from the committed benchmark data.

Commands:
  report --data DIR [--as-of YYYY-MM-DD]
                      Print each suite's figures, the combined score, each
                      model's best-value effort, the charted models at those
                      efforts in order, the data-driven Captain, Executor
                      (hard), and Executor (routine) rows, the preference rows
                      scored on their sources weighted equally, copy-paste
                      Markdown tables, and ROUTING.md's two mapping tables,
                      from the latest read of each suite. --as-of ignores
                      later reads. Every section is tab-separated except
                      tables and the last section, names, which are Markdown.
  changes --data DIR  List what moved between each suite's two latest reads.
  import --data DIR --format frontiercode|vulcanbench|table --file PATH
         --version V --date YYYY-MM-DD --url URL [--suite NAME]
                      Add one read of a suite to results.csv from a downloaded
                      leaderboard file. Earlier reads stay in the file. The
                      table format reads a plain CSV of model, effort, score,
                      pass_rate, cost_usd, and minutes for any suite named
                      with --suite.
  charts --data DIR --out DIR
                      Write routing-base.svg, routing-frontier.svg when
                      chart.json has a frontier block, and routing-table.svg
                      from recommendations.csv.

Every command prints a verdict on line 1: "OK ..." on success, or
"ERROR ..." naming the problem, with a non-zero exit. The script reads local
files only and never opens a network connection.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import io
import json
import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol, TypeVar, overload

# "none" is a model with no effort setting.
EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
RESULT_COLUMNS = (
    "suite", "suite_version", "model", "effort", "score", "pass_rate",
    "cost_usd", "minutes", "date_read", "source_url",
)
ROLE_INPUT_COLUMNS = ("role", "source", "url", "date_read", "says")
MODEL_COLUMNS = ("name", "model", "maker", "status", "note")
EFFORT_COLUMNS = ("label", "effort", "sources")
# N in "1% more quality is worth up to N% more cost", compounding: doubling the cost must buy
# 2 ** (1 / N) times the quality, about 15% more at N = 5. It sets each model's best-value effort
# and the value order between models, both judged on raw suite scores and costs.
BEST_VALUE_N = 5.0


def escape(text: str) -> str:
    """Escape &, <, and > for SVG text and attribute values, as xml.sax.saxutils.escape does, without its slow import."""
    return text.replace("&", "&amp;").replace(">", "&gt;").replace("<", "&lt;")


class DataError(Exception):
    """A problem in the data files that the caller must fix."""


def _iso_date(text: str, where: str) -> str:
    """Return text when it is a date written YYYY-MM-DD, or raise a DataError naming where it came from.

    Python 3.11 and later also parse 20260301 and 2026-W10-1. Reads compare dates as text, so only the
    one written form is safe: "2026-06-01" <= "20260301" is true.
    """
    try:
        if datetime.date.fromisoformat(text).isoformat() == text:
            return text
    except ValueError:
        pass
    raise DataError(f"{where} is not YYYY-MM-DD: {text!r}")


@dataclass(frozen=True)
class Result:
    suite: str
    suite_version: str
    model: str
    effort: str
    score: float
    pass_rate: float | None
    cost: float | None
    date_read: str
    minutes: float | None = None

    @property
    def setting(self) -> tuple[str, str]:
        return (self.model, self.effort)


@dataclass(frozen=True)
class Data:
    results: list[Result]  # the latest read of each suite
    history: list[Result]  # every read in the file
    suites: dict[str, bool]  # suite name -> in the base
    models: list[dict[str, str]]
    vendors: dict[str, dict]
    preference: dict[str, list[str]] = field(default_factory=dict)  # role -> the suites that score it, weighted equally
    frontier: dict = field(default_factory=dict)  # {"top": n, "min_suites": n}; empty draws no frontier chart
    names: list[dict[str, str]] = field(default_factory=list)  # models.csv rows: each name a source uses, and the model it means
    effort_labels: list[dict[str, str]] = field(default_factory=list)  # efforts.csv rows: each source's effort label, and our effort
    captain_suites: list[str] = field(default_factory=list)

    @property
    def makers(self) -> dict[str, str]:
        return {row["model"]: row["maker"] for row in self.names if row["name"] == row["model"]}

    @property
    def superseded(self) -> set[str]:
        return {row["model"] for row in self.names if row["name"] == row["model"] and row["status"] == "superseded"}

    @property
    def base(self) -> list[str]:
        return [name for name, in_base in self.suites.items() if in_base]


@overload
def _number(row: dict[str, str], column: str, line: int, required: Literal[True]) -> float: ...


@overload
def _number(row: dict[str, str], column: str, line: int, required: Literal[False] = False) -> float | None: ...


def _number(row: dict[str, str], column: str, line: int, required: bool = False) -> float | None:
    text = (row.get(column) or "").strip()
    if not text:
        if required:
            raise DataError(f"results.csv line {line}: {column} is empty")
        return None
    try:
        value = float(text)
    except ValueError:
        raise DataError(f"results.csv line {line}: {column} is not a number: {text!r}") from None
    if not math.isfinite(value):
        raise DataError(f"results.csv line {line}: {column} is not a number: {text!r}")
    return value


def _read_csv(path: Path, columns: tuple[str, ...], text: str | None = None) -> list[dict[str, str]]:
    if text is None:
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise DataError(f"missing file: {path.name}") from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    missing = [name for name in columns if name not in (reader.fieldnames or [])]
    if missing:
        raise DataError(f"{path.name} is missing column(s): {', '.join(missing)}")
    return list(reader)


def read_names(directory: Path) -> tuple[list[dict[str, str]], dict[str, str]]:
    """Read models.csv: one row per model, giving its maker and status, plus one row per other name a source uses for it.

    Returns the rows and the alias map from each other name to its model.
    """
    rows = [{key: (row.get(key) or "").strip() for key in MODEL_COLUMNS} for row in _read_csv(directory / "models.csv", MODEL_COLUMNS)]
    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        name, model = row["name"], row["model"]
        if not name or not model:
            raise DataError(f"models.csv line {line}: name and model are both required")
        if name in seen:
            raise DataError(f"models.csv line {line}: {name} is listed twice")
        seen.add(name)
        if name == model:
            if not row["maker"] or row["status"] not in ("current", "superseded"):
                raise DataError(f"models.csv line {line}: {model} needs a maker and a status of current or superseded")
        elif row["maker"] or row["status"]:
            raise DataError(f"models.csv line {line}: {name} is another name for {model}, so leave its maker and status to {model}'s own row")
    models = {row["model"] for row in rows if row["name"] == row["model"]}
    aliases = {row["name"]: row["model"] for row in rows if row["name"] != row["model"]}
    for name, model in aliases.items():
        if model not in models:
            raise DataError(f"models.csv: {name} names {model}, which has no row of its own")
    return rows, aliases


def read_effort_labels(directory: Path) -> tuple[list[dict[str, str]], dict[str, str]]:
    """Read efforts.csv: each label a source uses for an effort, and the effort it means here."""
    rows = [{key: (row.get(key) or "").strip() for key in EFFORT_COLUMNS} for row in _read_csv(directory / "efforts.csv", EFFORT_COLUMNS)]
    labels: dict[str, str] = {}
    for line, row in enumerate(rows, start=2):
        label = row["label"].lower()
        if not label or row["effort"] not in EFFORTS:
            raise DataError(f"efforts.csv line {line}: {row['label']!r} must map to one of {', '.join(EFFORTS)}")
        if label in labels:
            raise DataError(f"efforts.csv line {line}: {row['label']} is listed twice")
        labels[label] = row["effort"]
    return rows, labels


def load(directory: Path, results_text: str | None = None, as_of: str | None = None) -> Data:
    """Read and validate the data files. Every command uses this loader.

    results.csv keeps every read of every suite. The figures come from each
    suite's latest read, or its latest on or before as_of. results_text stands
    in for results.csv so import can validate before it writes.
    """
    try:
        chart = json.loads((directory / "chart.json").read_text(encoding="utf-8"))
        suites = {name: bool(entry["base"]) for name, entry in chart["suites"].items()}
        models = [dict(entry) for entry in chart["models"]]
        if "aliases" in chart:
            raise DataError("chart.json: aliases now live in models.csv, one row per other name")
        vendors = {name: dict(entry) for name, entry in chart.get("vendors", {}).items()}
        raw_captain_suites = chart.get("captain_suites", [])
        if not isinstance(raw_captain_suites, list) or not all(isinstance(name, str) for name in raw_captain_suites):
            raise DataError("chart.json: captain_suites must be a list of suite names")
        captain_suites: list[str] = []
        for name in raw_captain_suites:
            if name in captain_suites:
                raise DataError(f"chart.json: captain_suites lists {name} twice")
            if name not in suites:
                raise DataError(f"chart.json: captain_suites names {name}, but suites does not list it")
            captain_suites.append(name)
        preference = {role: list(names) for role, names in chart.get("preference", {}).items()}
        frontier = dict(chart.get("frontier", {}))
        if frontier:
            for key in ("top", "min_suites"):
                value = frontier.get(key)
                if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                    raise DataError(f"chart.json: frontier {key} must be a whole number of at least 1")
            if "superseded" in frontier:
                raise DataError("chart.json: superseded releases now live in models.csv, with status superseded")
        for role, names in preference.items():
            for name in names:
                if name not in suites:
                    raise DataError(f"chart.json: preference names {name} for {role}, but suites does not list it")
        listed = {(entry["model"], entry["provider"]) for entry in models}
        for provider, entry in vendors.items():
            retired = [key for key in ("everyday", "flagship") if key in entry]
            if retired:
                raise DataError(f"chart.json: vendors.{provider} sets retired key(s) {', '.join(retired)}; coding and Captain rows are now computed from data")
            unknown = sorted(set(entry) - {"rationed", "colour"})
            if unknown:
                raise DataError(f"chart.json: vendors.{provider} has unknown key(s): {', '.join(unknown)}")
            rationed = entry.setdefault("rationed", [])
            if not isinstance(rationed, list) or not all(isinstance(name, str) for name in rationed):
                raise DataError(f"chart.json: vendors.{provider}.rationed must be a list of model names")
            for name in rationed:
                if (name, provider) not in listed:
                    raise DataError(f"chart.json: vendors names {name} for {provider}, but models does not list it under {provider}")
        for entry in models:
            if entry["status"] not in ("current", "superseded"):
                raise DataError(f"chart.json: status of {entry['model']} must be current or superseded")
    except DataError:
        raise
    except FileNotFoundError:
        raise DataError("missing file: chart.json") from None
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise DataError(f"chart.json is malformed: {error}") from None

    _read_csv(directory / "role-inputs.csv", ROLE_INPUT_COLUMNS)
    names, aliases = read_names(directory)
    effort_labels, _ = read_effort_labels(directory)
    own = {row["model"]: row for row in names if row["name"] == row["model"]}
    for entry in models:
        if entry["model"] in aliases:
            raise DataError(f"chart.json: models lists {entry['model']}, which models.csv calls another name for {aliases[entry['model']]}")
        row = own.get(entry["model"])
        if row is None:
            raise DataError(f"chart.json: models lists {entry['model']}, which needs its own row in models.csv")
        if row["maker"] != entry["provider"]:
            raise DataError(f"chart.json: {entry['model']} is under {entry['provider']}, but models.csv gives its maker as {row['maker']}")
        if row["status"] != entry["status"]:
            raise DataError(f"chart.json lists {entry['model']} as {entry['status']}, but models.csv marks it {row['status']}")

    history: list[Result] = []
    seen: set[tuple[str, str, str, str]] = set()
    for line, row in enumerate(_read_csv(directory / "results.csv", RESULT_COLUMNS, results_text), start=2):
        if None in row or any(row[name] is None for name in RESULT_COLUMNS):
            raise DataError(f"results.csv line {line}: expected {len(RESULT_COLUMNS)} columns")
        suite, model, effort = row["suite"].strip(), row["model"].strip(), row["effort"].strip()
        model = aliases.get(model, model)
        if suite not in suites:
            raise DataError(f"results.csv line {line}: suite {suite} is not listed in chart.json")
        if effort not in EFFORTS:
            raise DataError(f"results.csv line {line}: unknown effort {effort!r}")
        score = _number(row, "score", line, required=True)
        if suites[suite] and not 0 <= score <= 100:
            raise DataError(f"results.csv line {line}: base suite score {score:g} is outside 0 to 100")
        cost = _number(row, "cost_usd", line)
        if cost is not None and cost <= 0:
            raise DataError(f"results.csv line {line}: cost_usd must be above zero")
        minutes = _number(row, "minutes", line)
        date_read = _iso_date(row["date_read"].strip(), f"results.csv line {line}: date_read")
        key = (suite, date_read, model, effort)
        if key in seen:
            raise DataError(f"results.csv line {line}: duplicate row for {suite}, {model}, {effort}, read {date_read}")
        seen.add(key)
        history.append(Result(
            suite, row["suite_version"].strip(), model, effort, score,
            _number(row, "pass_rate", line), cost, date_read, minutes,
        ))
    if as_of is not None:
        _iso_date(as_of, "--as-of")
        history = [result for result in history if result.date_read <= as_of]
        if not history:
            raise DataError(f"results.csv holds no read on or before {as_of}")
    latest: dict[str, str] = {}
    for result in history:
        latest[result.suite] = max(latest.get(result.suite, ""), result.date_read)
    results = [result for result in history if result.date_read == latest[result.suite]]
    return Data(results, history, suites, models, vendors, preference, frontier, names, effort_labels, captain_suites)


class _HasEffort(Protocol):
    @property
    def effort(self) -> str: ...


_EffortItem = TypeVar("_EffortItem", bound=_HasEffort)


def _by_effort(results: Sequence[_EffortItem]) -> list[_EffortItem]:
    return sorted(results, key=lambda result: EFFORTS.index(result.effort))


@dataclass(frozen=True)
class Combined:
    model: str
    effort: str
    quality: float
    cost: float | None
    suites: int
    raw: tuple[tuple[str, float, float], ...] = ()  # (suite, score, cost) for each base suite that priced this setting


def _cost(point: Combined) -> float:
    assert point.cost is not None, f"{point.model} {point.effort} has no cost"
    return point.cost


@dataclass(frozen=True)
class Scaled:
    quality: dict[str, dict[str, dict[str, float]]]  # suite -> model -> effort -> standard deviations from the suite's reference mean
    cost: dict[str, dict[str, dict[str, float]]]  # suite -> model -> effort -> log cost relative to the suite's typical reference setting
    reference: dict[str, int]  # suite -> settings it tested for the current charted models


def scale(data: Data) -> Scaled:
    """Standardize every base suite on its own.

    Each suite's scores are z-scored over the settings it tested for the
    current charted models, and its costs are taken relative to the geometric
    mean of those settings' costs. Every suite counts the same; none is a
    reference for the others.
    """
    base = data.base
    if not base:
        raise DataError("chart.json names no base suite")
    current = {entry["model"] for entry in data.models if entry["status"] == "current"}
    scaled: dict[str, dict[str, dict[str, float]]] = {}
    priced: dict[str, dict[str, dict[str, float]]] = {}
    reference: dict[str, int] = {}
    for name in base:
        rows = {r.setting: r for r in data.results if r.suite == name}
        chosen = [setting for setting in rows if setting[0] in current]
        reference[name] = len(chosen)
        if len(chosen) < 3:
            raise DataError(f"{name} holds fewer than three settings for the current charted models")
        scores = [rows[setting].score for setting in chosen]
        mean, spread = statistics.fmean(scores), statistics.pstdev(scores)
        if spread == 0:
            raise DataError(f"every current-model setting on {name} scores the same")
        costs = [math.log(cost) for setting in chosen if (cost := rows[setting].cost) is not None]
        level = statistics.fmean(costs) if costs else None
        scaled[name], priced[name] = {}, {}
        for (model, effort), row in rows.items():
            scaled[name].setdefault(model, {})[effort] = (row.score - mean) / spread
            if row.cost is not None and level is not None:
                priced[name].setdefault(model, {})[effort] = math.log(row.cost) - level
    return Scaled(scaled, priced, reference)


def combine(data: Data) -> tuple[list[Combined], dict[str, int]]:
    """Average the standardized base suites.

    A setting's score averages whichever suites tested it, shown as 50 plus 10
    for each standard deviation. Returns the combined rows and each suite's
    count of reference settings.
    """
    scales = scale(data)
    scaled, priced = scales.quality, scales.cost
    raw: dict[tuple[str, str], list[tuple[str, float, float]]] = {}
    for result in data.results:
        if data.suites[result.suite] and result.cost is not None:
            raw.setdefault(result.setting, []).append((result.suite, result.score, result.cost))
    combined = []
    for model in sorted({model for suite in scaled.values() for model in suite}):
        quality = _mean_by_effort([suite[model] for suite in scaled.values() if model in suite])
        cost = _mean_by_effort([suite[model] for suite in priced.values() if model in suite])
        for effort in sorted(quality, key=EFFORTS.index):
            tested = sum(1 for suite in scaled.values() if effort in suite.get(model, {}))
            combined.append(Combined(
                model, effort, 50 + 10 * quality[effort],
                math.exp(cost[effort]) if effort in cost else None, tested,
                tuple(sorted(raw.get((model, effort), []))),
            ))
    return combined, scales.reference


def _mean_by_effort(cells: list[dict[str, float]]) -> dict[str, float]:
    """Average one model's values effort by effort, over the suites that tested that effort."""
    efforts = {effort for values in cells for effort in values}
    return {e: statistics.fmean(values[e] for values in cells if e in values) for e in efforts}


def _score_ratio(new: float, old: float) -> float:
    """ln(new / old) for two suite scores, where a zero score is the worst result there is: any
    score beats it without limit, and two zeros tie."""
    if new == old:
        return 0.0
    if old == 0:
        return math.inf
    if new == 0:
        return -math.inf
    return math.log(new / old)


def value_gain(a: Combined, b: Combined) -> float | None:
    """How much better value setting b is than setting a, judged on raw suite scores and costs.

    Over the base suites that priced both settings, it averages ln(b's score / a's score) minus
    ln(b's cost / a's cost) / BEST_VALUE_N. Above zero, b's extra quality is worth its extra cost,
    or its saving is worth the quality it gives up. None when no suite priced both, or when each
    setting scored zero on a suite the other passed, so neither can be called better.
    """
    theirs = {suite: (score, cost) for suite, score, cost in b.raw}
    gains = [_score_ratio(theirs[suite][0], score) - math.log(theirs[suite][1] / cost) / BEST_VALUE_N
             for suite, score, cost in a.raw if suite in theirs]
    if not gains or (math.inf in gains and -math.inf in gains):
        return None
    return statistics.fmean(gains)


def _wins(point: Combined, field: list[Combined]) -> int:
    """How many other settings in field this setting is better value than."""
    return sum(1 for other in field if other is not point and (gain := value_gain(other, point)) is not None and gain > 0)


def _typical_cost(point: Combined) -> float:
    """The geometric mean of a setting's raw costs, for breaking ties toward the cheaper one."""
    return statistics.geometric_mean(cost for _, _, cost in point.raw) if point.raw else math.inf


def best_value_effort(points: list[Combined]) -> str | None:
    """The model's one best-value effort: the effort that is better value than every other effort.

    Each pair of efforts is compared by value_gain over the suites both were priced on. When
    efforts cover different suites, no effort may beat all the others; then the one with the most
    wins is taken, and a tie goes to the cheaper. A model with no priced effort has none.
    """
    priced = [point for point in _by_effort(points) if point.cost is not None]
    if not priced:
        return None
    return min(priced, key=lambda point: (-_wins(point, priced), _typical_cost(point))).effort


def _beats(a: Combined, b: Combined) -> bool:
    """Whether setting a should be listed ahead of setting b: a is better value over the suites both share.

    Two settings with no shared suite don't beat each other, and an exact tie goes to the model
    named first.
    """
    gain = value_gain(b, a)
    if gain is None:
        return False
    return gain > 0 or (gain == 0 and a.model < b.model)


def order(settings: list[Combined]) -> list[Combined]:
    """List settings so each goes ahead of every setting after it, by _beats.

    When no remaining setting goes ahead of all the others, as when settings share no suite or
    beat each other in a circle, the one that beats the most remaining settings goes next, then
    the one whose model is named first.
    """
    left = [row for row in settings if row.cost is not None]
    ordered = []
    while left:
        winners = [row for row in left if all(_beats(row, other) for other in left if other is not row)]
        pick = winners[0] if winners else min(left, key=lambda row: (-_wins(row, left), row.model))
        ordered.append(pick)
        left.remove(pick)
    return ordered


@dataclass(frozen=True)
class CaptainRow:
    setting: Combined
    score: float
    suite_scores: dict[str, float | None]
    inputs_present: int
    inputs_total: int


def captain_scores(data: Data, combined: list[Combined]) -> list[CaptainRow]:
    """Score unrationed current best-value settings equally on Base quality plus captain_suites.

    Each input (Base quality and each suite in data.captain_suites matched strictly on
    (suite, model, effort)) is z-scored across the unrationed models it covers when at
    least two models have non-zero spread. Each model's score is 50 + 10 * mean(z) over
    its available inputs, falling back to Base quality when no input has spread.
    """
    providers = {entry["model"]: entry["provider"] for entry in data.models if entry["status"] == "current"}
    marked = best_value_settings(combined)
    unrat = [
        row for row in combined
        if row.model in providers
        and (row.model, row.effort) in marked
        and row.cost is not None
        and providers[row.model] in data.vendors
        and row.model not in data.vendors[providers[row.model]].get("rationed", [])
    ]
    if not unrat:
        return []
    z_by_setting: dict[tuple[str, str], list[float]] = {(row.model, row.effort): [] for row in unrat}
    suite_set = set(data.captain_suites)
    by_key = (
        {(result.suite, result.model, result.effort): result.score
         for result in data.results if result.suite in suite_set}
        if suite_set else {}
    )
    samples = [[(row, row.quality) for row in unrat]] + [
        [(row, by_key[(suite, row.model, row.effort)]) for row in unrat if (suite, row.model, row.effort) in by_key]
        for suite in data.captain_suites
    ]
    for matched in samples:
        if len(matched) >= 2:
            vals = [value for _, value in matched]
            sd = statistics.pstdev(vals)
            if sd > 0:
                mean = statistics.fmean(vals)
                for row, value in matched:
                    z_by_setting[(row.model, row.effort)].append((value - mean) / sd)
    total_inputs = 1 + len(data.captain_suites)
    scored: list[CaptainRow] = []
    for row in unrat:
        zs = z_by_setting[(row.model, row.effort)]
        score = 50.0 + 10.0 * statistics.fmean(zs) if zs else row.quality
        suite_vals = {suite: by_key.get((suite, row.model, row.effort)) for suite in data.captain_suites}
        present = len(zs) if zs else 1
        scored.append(CaptainRow(row, score, suite_vals, present, total_inputs))
    return sorted(scored, key=lambda item: (-item.score, item.setting.cost or 0.0, item.setting.model))


def vendor_rows(data: Data, combined: list[Combined],
                skipped: list[str] | None = None) -> list[tuple[str, Combined, float]]:
    """Build the data-driven Captain, Executor (hard), and Executor (routine) rows as (role, setting, score).

    - Captain: each provider's highest-scoring unrationed best-value model on Base + captain_suites,
      ordered across providers by (-score, cost, model).
    - Executor (hard): each provider's highest-quality best-value model (allowing rationed),
      ordered across providers by (-quality, cost, model).
    - Executor (routine): each provider's first unrationed best-value model in value order (via order()),
      ordered across providers by order().
    """
    providers = {entry["model"]: entry["provider"] for entry in data.models if entry["status"] == "current"}
    marked = best_value_settings(combined)
    current_bv = [
        row for row in combined
        if row.model in providers and (row.model, row.effort) in marked and row.cost is not None
    ]
    rows: list[tuple[str, Combined, float]] = []

    cap_by_provider: dict[str, CaptainRow] = {}
    for item in captain_scores(data, combined):
        cap_by_provider.setdefault(providers[item.setting.model], item)
    if skipped is not None:
        for provider in data.vendors:
            if provider not in cap_by_provider:
                skipped.append(f"{provider} Captain (no unrationed best-value model)")
    rows += [("Captain", item.setting, item.score) for item in cap_by_provider.values()]

    hard_picks: list[Combined] = []
    for provider in data.vendors:
        cands = [row for row in current_bv if providers[row.model] == provider]
        if not cands:
            if skipped is not None:
                skipped.append(f"{provider} Executor (hard) (no best-value model)")
            continue
        hard_picks.append(min(cands, key=lambda row: (-row.quality, row.cost or 0.0, row.model)))
    hard_picks.sort(key=lambda row: (-row.quality, row.cost or 0.0, row.model))
    rows += [("Executor (hard)", pick, pick.quality) for pick in hard_picks]

    routine_picks: list[Combined] = []
    for provider, entry in data.vendors.items():
        rationed = set(entry.get("rationed", []))
        cands = [row for row in current_bv if providers[row.model] == provider and row.model not in rationed]
        if not cands:
            if skipped is not None:
                skipped.append(f"{provider} Executor (routine) (no unrationed best-value model)")
            continue
        routine_picks.append(order(cands)[0])
    rows += [("Executor (routine)", pick, pick.quality) for pick in order(routine_picks)]

    return rows


@dataclass(frozen=True)
class Preference:
    role: str
    model: str
    score: float
    sources: int
    effort: str | None  # the model's best-value effort in the base, if it has one


def preference_scores(data: Data, combined: list[Combined]) -> list[Preference]:
    """Score each current model on each preference row's sources, weighted equally.

    A source's scores are standardized across the current models it lists,
    taking each model's best score at any effort. A model's score is the mean
    over the sources that list it, on the base's scale: 50 plus 10 for each
    standard deviation. A source with no reads by the report date is left out.
    Rows come back best first within each role.
    """
    current = {entry["model"] for entry in data.models if entry["status"] == "current"}
    marked = dict(best_value_settings(combined))
    scored = []
    for role, names in data.preference.items():
        standard: dict[str, list[float]] = {}
        for name in names:
            best: dict[str, float] = {}
            for result in data.results:
                if result.suite == name and result.model in current:
                    best[result.model] = max(best.get(result.model, result.score), result.score)
            if not best:
                continue  # not read by the report date; score the row from the sources that were
            spread = statistics.pstdev(best.values()) if len(best) > 1 else 0
            if spread == 0:
                raise DataError(f"{name} needs at least two current models with different scores to score {role}")
            mean = statistics.fmean(best.values())
            for model, value in best.items():
                standard.setdefault(model, []).append((value - mean) / spread)
        rows = [Preference(role, model, 50 + 10 * statistics.fmean(values), len(values), marked.get(model))
                for model, values in standard.items()]
        scored += sorted(rows, key=lambda row: (-row.score, row.model))
    return scored


def best_value_settings(combined: list[Combined]) -> set[tuple[str, str]]:
    """Each model's best-value effort, as (model, effort) pairs."""
    by_model: dict[str, list[Combined]] = {}
    for row in combined:
        by_model.setdefault(row.model, []).append(row)
    picks = {model: best_value_effort(rows) for model, rows in by_model.items()}
    return {(model, effort) for model, effort in picks.items() if effort}


def candidates(data: Data, combined: list[Combined]) -> list[Combined]:
    """The charted models at their best-value efforts, in value order."""
    charted = {entry["model"] for entry in data.models}
    marked = best_value_settings(combined)
    return order([row for row in combined if row.model in charted and (row.model, row.effort) in marked])


def _relative(cost: float | None) -> str:
    return "missing" if cost is None else f"{cost:.2f}"


def _money(value: float | None) -> str:
    return "missing" if value is None else f"{value:.3f}"


def report(data: Data) -> list[str]:
    combined, reference = combine(data)
    outside = [name for name, in_base in data.suites.items() if not in_base]
    verdict = (
        f"OK routing evidence: {len(data.results)} rows from the latest read of each suite, "
        f"{len(data.history)} in the file; base suites: {', '.join(data.base)}"
    )
    if reference:
        verdict += "; current-model settings per suite: " + ", ".join(f"{name} {count}" for name, count in reference.items())
    if outside:
        verdict += f"; outside the base: {', '.join(outside)}"
    lines = [verdict, "# suite figures",
             "\t".join(("suite", "model", "effort", "score", "pass_rate", "cost_usd", "minutes"))]
    groups: dict[tuple[str, str], list[Result]] = {}
    for result in data.results:
        groups.setdefault((result.suite, result.model), []).append(result)
    for (suite, model) in sorted(groups):
        for result in _by_effort(groups[(suite, model)]):
            lines.append("\t".join((
                suite, model, result.effort, f"{result.score:.2f}",
                "missing" if result.pass_rate is None else f"{result.pass_rate:.2f}",
                _money(result.cost),
                "missing" if result.minutes is None else f"{result.minutes:.1f}",
            )))
    marked = best_value_settings(combined)
    lines += ["# combined",
              "\t".join(("model", "effort", "combined_quality", "relative_cost", "suites", "best_value"))]
    for row in combined:
        lines.append("\t".join((
            row.model, row.effort, f"{row.quality:.1f}", _relative(row.cost),
            f"{row.suites} of {len(data.base)}", "yes" if (row.model, row.effort) in marked else "",
        )))

    providers = {entry["model"]: entry["provider"] for entry in data.models}
    ordered_candidates = candidates(data, combined)
    lines += ["# candidates", "\t".join(("model", "provider", "effort", "combined_quality", "relative_cost", "suites"))]
    for pick in ordered_candidates:
        lines.append("\t".join((
            pick.model, providers[pick.model], pick.effort, f"{pick.quality:.1f}", _relative(pick.cost),
            f"{pick.suites} of {len(data.base)}",
        )))
    lines += ["# rows", "\t".join(("role", "provider", "model", "effort", "score", "relative_cost"))]
    skipped: list[str] = []
    built = vendor_rows(data, combined, skipped)
    if skipped:
        lines[0] += "; left out of rows: " + ", ".join(skipped)
    for role, pick, score in built:
        lines.append("\t".join((
            role, providers[pick.model], pick.model, pick.effort, f"{score:.1f}", _relative(pick.cost),
        )))
    pref_rows = preference_scores(data, combined)
    lines += ["# preference", "\t".join(("role", "provider", "model", "effort", "preference_score", "sources", "choice"))]
    chosen: dict[str, set[str]] = {}
    for row in pref_rows:
        taken = chosen.setdefault(row.role, set())
        choice = ""
        if providers[row.model] not in taken:
            taken.add(providers[row.model])
            choice = str(len(taken))
        lines.append("\t".join((
            row.role, providers[row.model], row.model, row.effort or "missing", f"{row.score:.1f}",
            f"{row.sources} of {len(data.preference[row.role])}", choice,
        )))
    return (
        lines
        + ["# tables"] + markdown_tables(data, combined, pref_rows, ordered_candidates)
        + ["# names"] + names_tables(data)
    )


def _table_score(value: float | None) -> str:
    if value is None:
        return "not listed"
    if value >= 100:
        return f"{value:.0f}"
    if value < 10:
        return f"{value:.2f}"
    return f"{value:.1f}"


def _markdown_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
        *("| " + " | ".join(cells) + " |" for cells in rows),
    ]


def markdown_tables(data: Data, combined: list[Combined], pref_rows: list[Preference],
                    ordered_candidates: list[Combined] | None = None) -> list[str]:
    """Copy-paste-ready Markdown tables for ROUTING.md: Base, Captain composite, and each preference role."""
    lines: list[str] = []
    by_key = {(result.suite, result.model, result.effort): result.score for result in data.results}

    if ordered_candidates is None:
        ordered_candidates = candidates(data, combined)
    base_suites = data.base
    base_rows = [
        [
            pick.model, pick.effort,
            *(_table_score(by_key.get((suite, pick.model, pick.effort))) for suite in base_suites),
            f"{pick.quality:.1f}", _relative(pick.cost), f"{pick.suites} of {len(base_suites)}",
        ]
        for pick in ordered_candidates
    ]
    lines += ["## Base", *_markdown_table(["Model", "Best value", *base_suites, "Combined quality", "Relative cost", "Suites"], base_rows)]

    cap_rows = captain_scores(data, combined)
    if cap_rows:
        captain_table_rows = [
            [
                item.setting.model, item.setting.effort, f"{item.setting.quality:.1f}",
                *(_table_score(item.suite_scores[suite]) for suite in data.captain_suites),
                f"{item.inputs_present} of {item.inputs_total}", f"{item.score:.1f}",
            ]
            for item in cap_rows
        ]
        lines += ["", "## Captain", *_markdown_table(["Model", "Effort", "Base", *data.captain_suites, "Inputs", "Score"], captain_table_rows)]

    best_by_suite: dict[tuple[str, str], float] = {}
    for result in data.results:
        key = (result.suite, result.model)
        if key not in best_by_suite or result.score > best_by_suite[key]:
            best_by_suite[key] = result.score
    for role, suite_names in data.preference.items():
        role_rows = [row for row in pref_rows if row.role == role]
        if not role_rows:
            continue
        pref_table_rows = [
            [row.model, *(_table_score(best_by_suite.get((suite, row.model))) for suite in suite_names), f"{row.score:.1f}"]
            for row in role_rows
        ]
        lines += ["", f"## {role}", *_markdown_table(["Model", *suite_names, "Score"], pref_table_rows)]
    return lines


def names_tables(data: Data) -> list[str]:
    """ROUTING.md's two mapping tables, as Markdown: other names the sources use, and effort labels."""
    own = {row["model"]: row for row in data.names if row["name"] == row["model"]}
    others: dict[str, list[str]] = {}
    for row in data.names:
        if row["name"] != row["model"]:
            others.setdefault(row["model"], []).append(row["name"])
    model_rows = [(model, own[model]["maker"], ", ".join(sorted(names))) for model, names in sorted(others.items())]
    labels: dict[str, list[str]] = {}
    for row in data.effort_labels:
        labels.setdefault(row["effort"], []).append(f"{row['label']} ({row['sources']})" if row["sources"] else row["label"])
    effort_rows = [(effort, "; ".join(labels[effort])) for effort in EFFORTS if effort in labels]
    return [
        *_markdown_table(["Model", "Maker", "Other names the sources use"], model_rows),
        "",
        *_markdown_table(["Effort", "Labels the sources use"], effort_rows),
    ]


def changes(data: Data) -> list[str]:
    """What moved between each suite's latest read and the read before it."""
    rows, single = [], []
    for suite in data.suites:
        dates = sorted({result.date_read for result in data.history if result.suite == suite})
        if len(dates) < 2:
            single.append(suite)
            continue
        before, after = ({result.setting: result for result in data.history if result.suite == suite and result.date_read == date}
                         for date in dates[-2:])
        for setting in sorted(set(before) | set(after), key=lambda pair: (pair[0], EFFORTS.index(pair[1]))):
            old, new = before.get(setting), after.get(setting)
            if old and new and (old.score, old.cost, old.pass_rate) == (new.score, new.cost, new.pass_rate):
                continue
            rows.append("\t".join((
                suite, *setting, "changed" if old and new else "added" if new else "removed",
                f"{old.score:.2f}" if old else "", f"{new.score:.2f}" if new else "",
                _money(old.cost) if old else "", _money(new.cost) if new else "", dates[-2], dates[-1],
            )))
    compared = len(data.suites) - len(single)
    verdict = f"OK compared the two latest reads of {compared} suite(s); {len(rows)} difference(s)"
    if single:
        verdict += f"; one read only: {', '.join(single)}"
    return [verdict, "# changes",
            "\t".join(("suite", "model", "effort", "change", "score_before", "score_after",
                       "cost_before", "cost_after", "read_before", "read_after")), *rows]


# Chart palette and type, from DESIGN.md.
NAVY, COBALT, GRAPHITE, PAPER = "#042458", "#0050CC", "#47577A", "#F6F7FA"
TEXT_FONT = "Baskerville,Georgia,serif"
TITLE_FONT = "Didot,'Bodoni MT',Georgia,serif"
FALLBACK_INKS = (NAVY, COBALT, GRAPHITE)
MODEL_DASHES = ("", "7 5", "2 5", "12 4 2 4")
COST_TICKS = (0.02, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200)
CHART_WIDTH = 1200
FOOTER = "One line per model, joining its efforts from lowest to highest. A dash pattern tells one provider's models apart."


@dataclass(frozen=True)
class Series:
    model: str
    provider: str
    current: bool
    suites: int
    points: list[Combined]


def _series(data: Data, rows: list[Combined]) -> list[Series]:
    """One entry per model chart.json lists that has priced results."""
    drawn = []
    for entry in data.models:
        points = [row for row in _by_effort([r for r in rows if r.model == entry["model"]]) if row.cost is not None]
        if points:
            drawn.append(Series(entry["model"], entry["provider"], entry["status"] == "current",
                                max(point.suites for point in points), points))
    return drawn


def _text(x: float, y: float, content: str, size: float, fill: str, **extra: str) -> str:
    attributes = "".join(f' {name.replace("_", "-")}="{value}"' for name, value in extra.items())
    family = extra.get("font_family")
    font = "" if family else f' font-family="{TEXT_FONT}"'
    return f'<text x="{x:.1f}" y="{y:.1f}"{font} font-size="{size:g}" fill="{fill}"{attributes}>{escape(content)}</text>'


@dataclass(frozen=True)
class Scale:
    """The axis ranges every panel of one figure shares."""
    low: float
    high: float
    floor: float
    ceiling: float

    @classmethod
    def of(cls, series: list[Series]) -> "Scale":
        costs = [_cost(point) for line in series for point in line.points]
        scores = [point.quality for line in series for point in line.points]
        pad = (max(scores) - min(scores)) * 0.08 or 1.0
        return cls(math.log10(min(costs)) - 0.06, math.log10(max(costs)) + 0.06, min(scores) - pad, max(scores) + pad)


def _spots(radii: tuple[int, ...], angles: tuple[int, ...]) -> list[tuple[float, float, str, int]]:
    """Label positions around a point, nearest ring first, as (dx, dy, text anchor, ring radius)."""
    out = []
    for radius in radii:
        for angle in angles:
            dx = radius * math.cos(math.radians(angle))
            out.append((dx, -radius * math.sin(math.radians(angle)), "start" if dx >= -0.01 else "end", radius))
    return out


LINE_LABEL_SPOTS = _spots((14, 30, 46, 62, 78, 94, 110, 126), (0, -30, 30, -60, 60, -90, 90, 180, -150, 150, -120, 120))
LEADER_MIN_REACH = 16  # px; a label closer than this to its point gets no leader line


def _leader_end(x: float, y: float, box: tuple[float, float, float, float]) -> tuple[float, float] | None:
    """Where a leader from a point at (x, y) meets its label's box, or None when the label sits close enough to need none."""
    near_x, near_y = min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3])
    return (near_x, near_y) if math.hypot(near_x - x, near_y - y) > LEADER_MIN_REACH else None


def _crosses(x: float, y: float, end: tuple[float, float], other: tuple[float, float, float, float]) -> bool:
    """Whether the leader from a point at (x, y) to end would run through the other box."""
    near_x, near_y = end
    steps = max(1, int(math.hypot(near_x - x, near_y - y) / 2))
    return any(other[0] <= x + (near_x - x) * i / steps <= other[2] and other[1] <= y + (near_y - y) * i / steps <= other[3]
               for i in range(steps + 1))


def _marker(effort: str, x: float, y: float, ink: str) -> str:
    """One data point, drawn in the shape that names its effort."""
    ring = f'stroke="{PAPER}" stroke-width="1.6" stroke-linejoin="round"'
    tag = f'class="point" data-effort="{effort}" data-x="{x:.1f}" data-y="{y:.1f}"'

    def polygon(corners: list[tuple[float, float]]) -> str:
        path = " ".join(f"{x + dx:.1f},{y + dy:.1f}" for dx, dy in corners)
        return f'<polygon {tag} points="{path}" fill="{ink}" {ring}/>'

    if effort == "none":
        return f'<circle {tag} cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{PAPER}" stroke="{ink}" stroke-width="1.8"/>'
    if effort == "minimal":
        return f'<circle {tag} cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{ink}" {ring}/>'
    if effort == "low":
        return f'<circle {tag} cx="{x:.1f}" cy="{y:.1f}" r="4.4" fill="{ink}" {ring}/>'
    if effort == "medium":
        return polygon([(-4.2, -4.2), (4.2, -4.2), (4.2, 4.2), (-4.2, 4.2)])
    if effort == "high":
        return polygon([(0, -5.6), (5.4, 4), (-5.4, 4)])
    if effort == "xhigh":
        return polygon([(0, -6), (5.2, 0), (0, 6), (-5.2, 0)])
    star = [(r * math.sin(math.radians(36 * i)), -r * math.cos(math.radians(36 * i))) for i in range(10) for r in ((7, 3.1)[i % 2],)]
    return polygon(star)


def _best_value_mark(x: float, y: float, ink: str, radius: float, tag: str) -> list[str]:
    """A soft tint of the line's color behind a point, edged with a hairline ring in the same color."""
    return [f'<circle class="knee-halo" cx="{x:.1f}" cy="{y:.1f}" r="{radius:g}" fill="{ink}" fill-opacity=".14"/>',
            f'<circle {tag} cx="{x:.1f}" cy="{y:.1f}" r="{radius:g}" fill="none" stroke="{ink}" stroke-width="1"/>']


def _frontier_mark(x: float, y: float, tag: str) -> str:
    """A navy ring around a setting that no cheaper setting beats."""
    return f'<circle {tag} cx="{x:.1f}" cy="{y:.1f}" r="10" fill="none" stroke="{NAVY}" stroke-width="1.6"/>'


def _effort_key(efforts: list[str], y: float, frontier: bool = False) -> list[str]:
    """The key every figure shares: one marker per effort, then the best-value or frontier mark."""
    out = [_text(40, y + 4, "Effort", 12, GRAPHITE, font_style="italic")]
    x = 86.0
    for effort in efforts:
        out.append(_marker(effort, x, y, NAVY).replace('class="point"', 'class="key"'))
        out.append(_text(x + 11, y + 4, effort.capitalize(), 12, NAVY, **{"class": "legend"}))
        x += 11 + 0.56 * 12 * len(effort) + 20
    x += 14
    if frontier:
        out.append(_frontier_mark(x, y, 'class="key-frontier"'))
        out.append(_text(x + 16, y + 4, "On the frontier: scores higher than every cheaper setting shown", 12, NAVY, **{"class": "legend"}))
        return out
    out += _best_value_mark(x, y, NAVY, 8.5, 'class="key-knee"')
    out.append(_text(x + 14, y + 4, f"Best-value effort: 1% more quality is worth up to {BEST_VALUE_N:g}% more cost", 12, NAVY, **{"class": "legend"}))
    return out


def _panel(x0: float, y0: float, width: float, height: float, scale: Scale,
           styled: list[tuple[Series, str, str]], legend: list[tuple[str, str, str]],
           y_label: str, x_label: str, frontier: list[Combined] | None = None) -> list[str]:
    """Draw one plot. styled pairs each highlighted series with its ink and dash.

    Given frontier settings, the plot marks those instead of each line's best-value effort,
    and bolds the names of models with a setting on the frontier instead of current models.
    """
    left, right, top, bottom = 62, 128, 46, 44
    size = 13.0
    widths = [32 + 0.56 * (size - 1) * len(name) + 18 for name, _, _ in legend]
    rows_used, run = 1, 0.0
    for wide in widths:
        if run and run + wide > width - left - right + 100:
            rows_used, run = rows_used + 1, 0.0
        run += wide
    top += 18 * (rows_used - 1)

    def px(cost: float) -> float:
        return x0 + left + (math.log10(cost) - scale.low) / (scale.high - scale.low) * (width - left - right)

    def py(score: float) -> float:
        return y0 + height - bottom - (score - scale.floor) / (scale.ceiling - scale.floor) * (height - top - bottom)

    out: list[str] = []
    for tick in COST_TICKS:
        if scale.low <= math.log10(tick) <= scale.high:
            out.append(f'<line x1="{px(tick):.1f}" x2="{px(tick):.1f}" y1="{y0 + top:.1f}" y2="{y0 + height - bottom:.1f}" stroke="{GRAPHITE}" stroke-opacity=".16"/>')
            out.append(_text(px(tick), y0 + height - bottom + 17, f"{tick:g}×", size - 1, GRAPHITE, text_anchor="middle"))
    step = next((s for s in (0.5, 1, 2, 5, 10, 20, 50) if (scale.ceiling - scale.floor) / s <= 6), 50)
    tick = math.ceil(scale.floor / step) * step
    while tick <= scale.ceiling:
        out.append(f'<line x1="{x0 + left:.1f}" x2="{x0 + width - right:.1f}" y1="{py(tick):.1f}" y2="{py(tick):.1f}" stroke="{GRAPHITE}" stroke-opacity=".16"/>')
        out.append(_text(x0 + left - 8, py(tick) + 4, f"{tick:g}", size - 1, GRAPHITE, text_anchor="end"))
        tick += step
    out.append(f'<rect x="{x0 + left:.1f}" y="{y0 + top:.1f}" width="{width - left - right:.1f}" height="{height - top - bottom:.1f}" fill="none" stroke="{GRAPHITE}" stroke-opacity=".45"/>')
    if x_label:
        out.append(_text(x0 + left + (width - left - right) / 2, y0 + height - 6, x_label, size, GRAPHITE, text_anchor="middle"))
    if y_label:
        middle = y0 + top + (height - top - bottom) / 2
        out.append(f'<text transform="translate({x0 + 16:.1f},{middle:.1f}) rotate(-90)" font-family="{TEXT_FONT}" font-size="{size:g}" fill="{GRAPHITE}" text-anchor="middle">{escape(y_label)}</text>')

    # Legend: a short sample of each line, then its name in text ink.
    key_x, key_y = x0 + left, y0 + 32
    for (name, ink, dash), wide in zip(legend, widths):
        if key_x > x0 + left and key_x - (x0 + left) + wide > width - left - right + 100:
            key_x, key_y = x0 + left, key_y + 18
        stroke = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<line x1="{key_x:.1f}" x2="{key_x + 26:.1f}" y1="{key_y:.1f}" y2="{key_y:.1f}" stroke="{ink}" stroke-width="2"{stroke} stroke-linecap="round"/>')
        out.append(_text(key_x + 32, key_y + 4, name, size - 1, NAVY, **{"class": "legend"}))
        key_x += wide

    ink_points: list[tuple[float, float]] = []
    blocked: list[tuple[float, float, float, float]] = []
    line_labels = []
    # Best-value marks go down first, so every line and point stays crisp on top of the tint.
    rings = []
    if frontier:
        edge = [(px(_cost(point)), py(point.quality)) for point in frontier]
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in edge)
        out.append(f'<polyline class="frontier-band" points="{path}" fill="none" stroke="{NAVY}" stroke-opacity=".1" stroke-width="12" stroke-linejoin="round" stroke-linecap="round"/>')
        out.append(f'<polyline class="frontier-line" points="{path}" fill="none" stroke="{NAVY}" stroke-opacity=".6" stroke-width="1.2" stroke-dasharray="5 4"/>')
        for point, (x, y) in zip(frontier, edge):
            rings.append(_frontier_mark(x, y, f'class="frontier" data-model="{escape(point.model)}" data-effort="{point.effort}" data-x="{x:.1f}" data-y="{y:.1f}"'))
            blocked.append((x - 11, y - 11, x + 11, y + 11))
        for (ax, ay), (bx, by) in zip(edge, edge[1:]):  # labels keep clear of the frontier line too
            steps = max(1, int(math.hypot(bx - ax, by - ay) / 4))
            ink_points += [(ax + (bx - ax) * i / steps, ay + (by - ay) * i / steps) for i in range(steps + 1)]
    for line, ink, _ in styled if frontier is None else []:
        if line.current and len(line.points) > 1:
            effort = best_value_effort(line.points)
            for point in line.points:
                if point.effort == effort:
                    x, y = px(_cost(point)), py(point.quality)
                    halo, ring = _best_value_mark(x, y, ink, 11, f'class="knee" data-model="{escape(line.model)}"')
                    out.append(halo)
                    rings.append(ring)
                    blocked.append((x - 12, y - 12, x + 12, y + 12))
    for line, ink, dash in styled:
        stroke = f' stroke-dasharray="{dash}"' if dash else ""
        spots = [(px(_cost(point)), py(point.quality)) for point in line.points]
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in spots)
        out.append(f'<polyline class="series" data-model="{escape(line.model)}" data-suites="{line.suites}" points="{path}" fill="none" stroke="{ink}" stroke-width="2"{stroke} stroke-linejoin="round" stroke-linecap="round"/>')
        for (ax, ay), (bx, by) in zip(spots, spots[1:]):
            steps = max(1, int(math.hypot(bx - ax, by - ay) / 4))
            ink_points += [(ax + (bx - ax) * i / steps, ay + (by - ay) * i / steps) for i in range(steps + 1)]
        for x, y in spots:
            blocked.append((x - 6, y - 6, x + 6, y + 6))
        out += [_marker(point.effort, x, y, ink) for point, (x, y) in zip(line.points, spots)]
        name = f"{line.model} ({line.suites})"
        bold = any(point.model == line.model for point in frontier) if frontier else line.current
        line_labels.append((spots[-1][0], spots[-1][1], name, bold))

    out += rings
    frame = (x0 + left + 2, y0 + top + 2, x0 + width - 4, y0 + height - bottom - 2)
    placed: list[tuple[float, float, float, float]] = []  # the label boxes drawn so far

    def place(x: float, y: float, text: str, text_size: float, spots, leader: bool, **attributes: str) -> None:
        """Put a label at the nearest spot clear of lines, markers, and other labels."""
        wide = 0.56 * text_size * len(text)
        best = None
        for dx, dy, anchor, reach in spots:
            start = x + dx if anchor == "start" else x + dx - wide
            base = y + dy + text_size / 3
            box = (start - 2, base - text_size, start + wide + 2, base + 4)
            on_ink = sum(1 for ix, iy in ink_points if box[0] - 2 <= ix <= box[2] + 2 and box[1] - 2 <= iy <= box[3] + 2)
            on_block = sum(1 for other in blocked if box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3])
            outside = box[0] < frame[0] or box[2] > frame[2] or box[1] < frame[1] or box[3] > frame[3]
            end = _leader_end(x, y, box) if leader else None
            crossed = sum(1 for other in placed if _crosses(x, y, end, other)) if end else 0
            penalty = 25 * on_ink + 1000 * (on_block + crossed) + (400 if outside else 0) + reach
            if best is None or penalty < best[0]:
                best = (penalty, box, anchor, x + dx, base)
        assert best is not None
        _, box, anchor, tx, ty = best
        blocked.append(box)
        placed.append(box)
        end = _leader_end(x, y, box) if leader else None
        if end:
            near_x, near_y = end
            out.append(f'<line class="leader" x1="{x:.1f}" y1="{y:.1f}" x2="{near_x:.1f}" y2="{near_y:.1f}" stroke="{GRAPHITE}" stroke-width="0.8"/>')
            steps = int(math.hypot(near_x - x, near_y - y) / 4)
            ink_points.extend((x + (near_x - x) * i / steps, y + (near_y - y) * i / steps) for i in range(2, steps))
        out.append(_text(tx, ty, text, text_size, NAVY, text_anchor=anchor, **attributes))

    for x, y, text, bold in sorted(line_labels, key=lambda label: (not label[3], label[1])):
        place(x, y, text, size, LINE_LABEL_SPOTS, True, font_weight="600" if bold else "400", **{"class": "line-label"})
    return out


def provider_inks(data: Data) -> dict[str, str]:
    """Each provider's color: the one chart.json gives it, or a fallback in order."""
    providers = list(dict.fromkeys(entry["provider"] for entry in data.models))
    plain = iter(FALLBACK_INKS * len(providers))
    return {provider: data.vendors.get(provider, {}).get("colour") or next(plain) for provider in providers}


def _styles(series: list[Series], inks: dict[str, str]) -> dict[str, tuple[str, str]]:
    """Give each model its provider's ink and its own dash, the same in every figure."""
    styles = {}
    for line in series:
        peers = [other.model for other in series if other.provider == line.provider and other.current]
        ink = inks[line.provider]
        styles[line.model] = (ink, MODEL_DASHES[peers.index(line.model) % len(MODEL_DASHES)]) if line.current else (GRAPHITE, "1 4")
    return styles


def _corner_marks(w: float, h: float) -> str:
    return f"M14 26V14H26M{w - 26} 14H{w - 14}V26M14 {h - 26}V{h - 14}H26M{w - 26} {h - 14}H{w - 14}V{h - 26}"


def _ground(w: int, h: int) -> list[str]:
    """Chalk Paper, the hairline that holds it on a white page, and the corner marks."""
    return [
        f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{GRAPHITE}" stroke-opacity=".32"/>',
        f'<path d="{_corner_marks(w, h)}" fill="none" stroke="{GRAPHITE}" stroke-opacity=".5"/>',
    ]


def _svg_open(chart_id: str, w: int, h: int, title: str, desc: str) -> list[str]:
    title_id, desc_id = f"{chart_id}-title", f"{chart_id}-desc"
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="{title_id} {desc_id}">',
        f'<title id="{title_id}">{escape(title)}</title>',
        f'<desc id="{desc_id}">{escape(desc)}</desc>',
    ]


def _frame(body: list[str], title: str, subtitle: str, desc: str, footer: list[str], h: int, efforts: list[str],
           chart_id: str, frontier: bool = False) -> str:
    w, h = CHART_WIDTH, h + 26
    return "\n".join([
        *_svg_open(chart_id, w, h, title, desc),
        *_ground(w, h),
        _text(40, 52, title, 30, NAVY, font_family=TITLE_FONT),
        _text(40, 78, subtitle, 15, COBALT, font_weight="600"),
        *_effort_key(efforts, 104, frontier),
        '<g transform="translate(0,26)">',
        *body,
        "</g>",
        *[_text(40, h - 18 - 16 * (len(footer) - 1 - index), line, 12, GRAPHITE) for index, line in enumerate(footer)],
        "</svg>",
    ]) + "\n"


def frontier_field(data: Data, combined: list[Combined]) -> tuple[list[Series], list[Combined]]:
    """The top models by best combined score, and the settings among them that no cheaper one beats.

    A model qualifies when at least min_suites base suites scored it at any
    effort and neither models.csv nor chart.json marks it superseded. The frontier runs over
    the drawn models only: a near-free model far below them would otherwise
    join it and squeeze the rest of the chart. Models the routing page covers
    count as current, so they keep their provider's color.
    """
    config = data.frontier
    skip = data.superseded | {entry["model"] for entry in data.models if entry["status"] == "superseded"}
    routed = {entry["model"]: entry["provider"] for entry in data.models if entry["status"] == "current"}
    scored = scale(data).quality
    field_, peak = [], {}
    for model in sorted({row.model for row in combined} - skip):
        suites = sum(1 for suite in scored.values() if model in suite)
        rows = [r for r in combined if r.model == model]
        points = [row for row in _by_effort(rows) if row.cost is not None]
        if suites >= config["min_suites"] and points:
            field_.append(Series(model, routed.get(model, ""), model in routed, suites, points))
            peak[model] = max(row.quality for row in rows)  # rank by every scored effort, priced or not
    field_ = sorted(field_, key=lambda line: (-peak[line.model], line.model))[:config["top"]]
    edge, best = [], -math.inf
    for point in sorted((point for line in field_ for point in line.points), key=lambda point: (point.cost, -point.quality)):
        if point.quality > best or (edge and (point.cost, point.quality) == (edge[-1].cost, edge[-1].quality)):
            edge.append(point)  # a setting at exactly the same cost and score as a frontier one is on it too
            best = point.quality
    return field_, edge


def charts(data: Data) -> dict[str, str]:
    """Build the chart files as SVG text, keyed by file name."""
    combined, _ = combine(data)
    base = data.base
    read = max(result.date_read for result in data.results if result.suite in base)
    versions = {result.suite: result.suite_version for result in data.results}
    everyone = _series(data, combined)
    if not everyone:
        raise DataError("none of the models chart.json lists has results with a cost")
    scale = Scale.of(everyone)
    y_label = "Combined quality (50 = the average charted setting)"
    x_label = "Relative cost per task (1 = a typical charted setting), log scale"
    efforts = [effort for effort in EFFORTS if any(point.effort == effort for line in everyone for point in line.points)]
    notes = [f"{FOOTER} The marker's shape names the effort.",
             f"The number beside a name counts the suites that tested it at any effort, of {len(base)}. Data read {read}.",
             "Suites: " + ", ".join(f"{suite} {versions.get(suite, '')}".strip() for suite in base) + "."]

    inks = provider_inks(data)
    styles = _styles(everyone, inks)
    styled = [(line, *styles[line.model]) for line in everyone]
    providers = list(dict.fromkeys(line.provider for line in everyone))
    legend = [(provider, inks[provider], "") for provider in providers]
    together = _frame(
        _panel(30, 100, CHART_WIDTH - 60, 600, scale, styled, legend, y_label, x_label),
        "What each model gains as you raise its effort",
        f"{len(base)} benchmark suites on one scale. Color names the provider, shape names the effort, and each line is labeled with its model.",
        f"Combined quality against relative cost per task across {len(base)} benchmark suites for {len(everyone)} models from {len(providers)} providers, data read {read}. Each line joins a model's effort settings from lowest to highest, and a ring marks each model's best-value effort.",
        notes, 776, efforts, "routing-base",
    )

    files = {"routing-base.svg": together}
    if data.frontier:
        field_, edge = frontier_field(data, combined)
        if not field_:
            raise DataError("no model meets the frontier chart's suite minimum")
        others = (GRAPHITE, "1 4")
        drawn: list[tuple[Series, str, str]] = []
        for line in field_:
            ink, dash = styles[line.model] if line.current else others
            drawn.append((line, ink, dash))
        shown = list(dict.fromkeys(line.provider for line in field_ if line.current))
        key = [(provider, inks[provider], "") for provider in shown] + ([("Not routed here", *others)] if any(not line.current for line in field_) else [])
        field_efforts = [effort for effort in EFFORTS if any(point.effort == effort for line in field_ for point in line.points)]
        files["routing-frontier.svg"] = _frame(
            _panel(30, 100, CHART_WIDTH - 60, 600, Scale.of(field_), drawn, key, y_label, x_label, frontier=edge),
            "Where the frontier sits among the top models",
            f"The top {len(field_)} models scored by at least {data.frontier['min_suites']} of {len(base)} suites, on the same scale. Outlined settings sit on the frontier.",
            f"Combined quality against relative cost per task for the top {len(field_)} current models scored by at least {data.frontier['min_suites']} of {len(base)} benchmark suites, data read {read}. Colored lines show routed models, gray dotted lines show other models, and outlined markers sit on the Pareto frontier.",
            [FOOTER,
             "Colored lines are the models this page routes; gray dotted lines are the rest. Bold names have at least one setting on the frontier.",
             f"The number beside a name counts the suites that scored it at any effort, of {len(base)}. Superseded releases are left out. Data read {read}.",
             "Suites: " + ", ".join(f"{suite} {versions.get(suite, '')}".strip() for suite in base) + "."],
            792, field_efforts, "routing-frontier", frontier=True,
        )
    return files


RECOMMENDATION_COLUMNS = ("role", "choice", "provider", "model", "model_id", "effort", "judgment", "reviewed")


def table_chart(directory: Path, data: Data) -> str | None:
    """Draw recommendations.csv as a shareable figure, one row per role. None when the file is absent."""
    path = directory / "recommendations.csv"
    if not path.is_file():
        return None
    by_role: dict[str, list[tuple[int, str, str, str, bool]]] = {}
    dates = []
    known = provider_inks(data)
    for line, row in enumerate(_read_csv(path, RECOMMENDATION_COLUMNS), start=2):
        if None in row or any(row[name] is None for name in RECOMMENDATION_COLUMNS):
            raise DataError(f"recommendations.csv line {line}: expected {len(RECOMMENDATION_COLUMNS)} columns")
        _iso_date(row["reviewed"], f"recommendations.csv line {line}: reviewed")
        if (row["effort"] not in EFFORTS or row["judgment"] not in ("", "yes") or row["choice"] not in ("1", "2", "3")
                or row["provider"] not in known or not row["model"].strip() or not row["model_id"].strip()):
            raise DataError(f"recommendations.csv line {line}: needs choice 1 to 3, a provider chart.json lists, a model and id, "
                            "a known effort, and judgment empty or yes")
        picks = by_role.setdefault(row["role"], [])
        if any(pick[0] == int(row["choice"]) for pick in picks):
            raise DataError(f"recommendations.csv line {line}: {row['role']} has choice {row['choice']} twice")
        picks.append((int(row["choice"]), row["provider"], row["model"], row["effort"], row["judgment"] == "yes"))
        dates.append(row["reviewed"])
    if not by_role:
        raise DataError("recommendations.csv holds no picks")
    rows = [(role, [pick[1:] for pick in sorted(picks)]) for role, picks in by_role.items()]
    reviewed = max(dates)
    left, label_w, top, row_h = 40, 215, 150, 92
    col_w = (CHART_WIDTH - 2 * left - label_w) / 3
    body = []
    for index, heading in enumerate(("First choice", "Second choice", "Third choice")):
        body.append(_text(left + label_w + index * col_w + 16, top - 14, heading, 13, GRAPHITE, font_style="italic"))
    for number, (role, picks) in enumerate(rows):
        y = top + number * row_h
        body.append(f'<line x1="{left}" x2="{CHART_WIDTH - left}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRAPHITE}" stroke-opacity=".3"/>')
        body.append(_text(left, y + row_h / 2 + 7, role, 20, NAVY, font_family=TITLE_FONT))
        for column, (provider, name, effort, judged) in enumerate(picks):
            x = left + label_w + column * col_w + 16
            color = known[provider]
            body.append(f'<rect x="{x - 16:.1f}" y="{y + 18:.1f}" width="4" height="{row_h - 36:.1f}" rx="2" fill="{color}"/>')
            body.append(_text(x, y + 40, name + (" *" if judged else ""), 18, NAVY, font_weight="600"))
            body.append(_text(x, y + 67, f"{effort.capitalize()} effort · {provider}", 14, GRAPHITE))
    end = top + len(rows) * row_h
    body.append(f'<line x1="{left}" x2="{CHART_WIDTH - left}" y1="{end:.1f}" y2="{end:.1f}" stroke="{GRAPHITE}" stroke-opacity=".3"/>')
    footer = ["Take the first model in a row that you can run. The bar's color names the provider.",
              "* Maintainer's judgment overriding the benchmark method (see ROUTING.md). Last reviewed " + reviewed + "."]
    summary = " ".join(
        f"{role}: " + ", ".join(f"{name} at {effort}" + (" (maintainer judgment)" if judged else "") for _, name, effort, judged in picks) + "."
        for role, picks in rows
    )
    desc = f"Model recommendations by role, last reviewed {reviewed}. {summary}"
    h = end + 80
    return "\n".join([
        *_svg_open("routing-table", CHART_WIDTH, h, "Which model to use for which work", desc),
        *_ground(CHART_WIDTH, h),
        _text(left, 52, "Which model to use for which work", 30, NAVY, font_family=TITLE_FONT),
        _text(left, 80, "Three providers per row, best first, each at the effort setting worth its cost.", 15, COBALT, font_weight="600"),
        *body,
        *[_text(left, h - 34 + 16 * index, line, 12, GRAPHITE) for index, line in enumerate(footer)],
        "</svg>",
    ]) + "\n"


SOURCE_SUITES = {"frontiercode": "FrontierCode", "vulcanbench": "VulcanBench"}
TABLE_COLUMNS = ("model", "effort", "score", "pass_rate", "cost_usd", "minutes")


def _plain(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _source_rows(fmt: str, path: Path) -> list[tuple[str, str, str, str, str, str]]:
    """Read a downloaded leaderboard into (model, effort, score, pass_rate, cost, minutes)."""
    rows = []
    try:
        if fmt == "table":
            with path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                missing = [name for name in TABLE_COLUMNS if name not in (reader.fieldnames or [])]
                if missing:
                    raise ValueError(f"missing column(s): {', '.join(missing)}")
                for entry in reader:
                    rows.append((
                        entry["model"], entry["effort"].strip().lower(), f"{float(entry['score']):.2f}",
                        f"{float(entry['pass_rate']):.2f}" if entry["pass_rate"] else "",
                        _plain(float(entry["cost_usd"])) if entry["cost_usd"] else "",
                        _plain(float(entry["minutes"])) if entry["minutes"] else "",
                    ))
        elif fmt == "frontiercode":
            source = json.loads(path.read_text(encoding="utf-8"))
            for model, efforts in source["data"].items():
                for effort, subsets in efforts.items():
                    entry = subsets["main"]
                    cost, minutes = entry.get("cost"), entry.get("duration_min")
                    rows.append((
                        model, effort, f"{entry['new_score'] * 100:.2f}", f"{entry['correct'] * 100:.2f}",
                        "" if cost is None else _plain(cost), "" if minutes is None else _plain(minutes),
                    ))
        else:
            with path.open(newline="", encoding="utf-8") as handle:
                for entry in csv.DictReader(handle):
                    rows.append((
                        entry["model"], entry["effort"], f"{float(entry['combined_33']):.2f}",
                        f"{100 * int(entry['passed']) / int(entry['passed_of']):.2f}",
                        _plain(float(entry["mean_usd"])) if entry["mean_usd"] else "",
                        _plain(float(entry["mean_minutes"])) if entry["mean_minutes"] else "",
                    ))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError) as error:
        raise DataError(f"{path.name} is not a readable {fmt} file: {error!r}") from None
    if not rows:
        raise DataError(f"{path.name} holds no results")
    return rows


def import_source(directory: Path, fmt: str, path: Path, version: str, date: str, url: str,
                  suite: str | None = None) -> str:
    """Add one read of a suite to results.csv, leaving every other row as written.

    The file is append-only: a new read goes after the rows already there.
    Importing a suite again on the same date replaces that day's read in place.
    """
    suite = suite or SOURCE_SUITES.get(fmt)
    if not suite:
        raise DataError("a table import needs --suite with the suite's name")
    results_path = directory / "results.csv"
    try:
        existing = [line for line in results_path.read_text(encoding="utf-8").splitlines()[1:] if line]
    except FileNotFoundError:
        existing = []
    _, labels = read_effort_labels(directory)
    fresh = []
    for model, effort, score, pass_rate, cost, minutes in _source_rows(fmt, path):
        label = effort.strip().lower()
        model = model.removeprefix("Claude ").strip()
        if label not in labels:
            raise DataError(f"{path.name}: {model} has effort label {label!r}, which efforts.csv doesn't map; add a row or leave the row out")
        effort = labels[label]
        cells = io.StringIO()
        csv.writer(cells, lineterminator="").writerow((suite, version, model, effort, score, pass_rate, cost, minutes, date, url))
        fresh.append(((model, EFFORTS.index(effort) if effort in EFFORTS else -1), cells.getvalue()))
    fresh_lines = [line for _, line in sorted(fresh, key=lambda pair: pair[0])]

    body, slot = [], None
    for line in existing:
        cells = next(csv.reader([line]))
        if len(cells) != len(RESULT_COLUMNS):
            raise DataError(f"results.csv has a row without {len(RESULT_COLUMNS)} columns: {line!r}")
        if cells[0] == suite and cells[8] == date:
            slot = len(body) if slot is None else slot
            continue
        body.append(line)
    slot = len(body) if slot is None else slot
    body[slot:slot] = fresh_lines
    text = "\n".join([",".join(RESULT_COLUMNS), *body]) + "\n"
    data = load(directory, results_text=text)
    results_path.write_text(text, encoding="utf-8")
    reads = len({result.date_read for result in data.history if result.suite == suite})
    return f"OK imported {len(fresh_lines)} {suite} rows read {date}; results.csv now holds {reads} read(s) of {suite} and {len(data.history)} rows"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--data", type=Path, default=Path("docs/routing"))
    report_parser = commands.add_parser("report", help="print the figures", parents=[shared])
    report_parser.add_argument("--as-of", help="use only reads on or before this date, YYYY-MM-DD")
    commands.add_parser("changes", help="list what moved between each suite's two latest reads", parents=[shared])
    import_parser = commands.add_parser("import", help="add one read of a suite from a downloaded file", parents=[shared])
    import_parser.add_argument("--format", choices=[*sorted(SOURCE_SUITES), "table"], required=True)
    import_parser.add_argument("--suite", help="suite name, required for --format table")
    import_parser.add_argument("--file", type=Path, required=True)
    import_parser.add_argument("--version", required=True)
    import_parser.add_argument("--date", required=True)
    import_parser.add_argument("--url", required=True)
    charts_parser = commands.add_parser("charts", help="write the chart files", parents=[shared])
    charts_parser.add_argument("--out", type=Path, default=Path("docs/assets"))
    args = parser.parse_args(argv)
    try:
        if args.command == "report":
            print("\n".join(report(load(args.data, as_of=args.as_of))))
        elif args.command == "changes":
            print("\n".join(changes(load(args.data))))
        elif args.command == "import":
            print(import_source(args.data, args.format, args.file, args.version, args.date, args.url, args.suite))
        elif args.command == "charts":
            data = load(args.data)
            files = charts(data)
            table = table_chart(args.data, data)
            if table:
                files["routing-table.svg"] = table
            args.out.mkdir(parents=True, exist_ok=True)
            for name, text in files.items():
                (args.out / name).write_text(text, encoding="utf-8")
            print(f"OK wrote {', '.join(files)} to {args.out}")
    except DataError as error:
        print(f"ERROR {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
