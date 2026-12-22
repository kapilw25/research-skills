#!/usr/bin/env python3
"""Agreement and yes-rates from an exported human-rating-yesno JSON (format v3, v4 or v5).

usage: python3 -I analyze.py <answers.json> [--round <key>] [--json out.json] [--groups groups.json]
       python3 -I analyze.py --selftest

A v5 export holds every round of a page (one tab each); --round picks the one to analyze (needed when there are several).
Answers to items of other rounds are counted under dropped.other_round, and a rater with no answer in the round is left out.

Practice answers (practice=true) and answers to ids that are not rated items are dropped first and counted under "dropped".
Per question: yes-rate per rater, majority-yes rate with a 95% bootstrap interval over items, Fleiss' kappa over all raters
(items every rater answered), pairwise Cohen's kappa, and raw percent agreement. Questions of a question set are reported as
"<kind>.<key>" over the items of that kind. --groups maps item_id -> group name (e.g. {"h001": "candidate", "h002": "control"})
and adds per-group majority-yes rates. Per rater, "plays" gives the share of rated items with at least one read-aloud play
(v4 exports). Standard library only."""
import argparse
import itertools
import json
import random
import sys
from collections import defaultdict

FORMATS = ("human-rating-yesno/v3", "human-rating-yesno/v4")
ROUNDS_FORMAT = "human-rating-yesno/v5"


def select_round(d, rnd):
    """A v5 export (every round of the page) as the v4 shape of one round."""
    rounds = d["rounds"]
    if rnd is None:
        if len(rounds) != 1:
            sys.exit(f"analyze: this export has rounds {list(rounds)}: pick one with --round")
        rnd = next(iter(rounds))
    if rnd not in rounds:
        sys.exit(f"analyze: no round {rnd!r} in this export (rounds {list(rounds)})")
    spec, other, raters = rounds[rnd], 0, []
    ids = set(spec["item_ids"])
    for x in d["raters"]:
        kept = [a for a in x["answers"] if a["item_id"] in ids or a.get("practice")]
        other += len(x["answers"]) - len(kept)
        if any(not a.get("practice") for a in kept):
            raters.append(dict(x, answers=kept))
    return {"format": FORMATS[1], "questions": spec["questions"], "question_sets": spec["question_sets"],
            "item_ids": spec["item_ids"], "item_kinds": spec["item_kinds"], "practice_ids": d.get("practice_ids", []),
            "raters": raters}, rnd, other


def cohen(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def fleiss(rows):  # rows: list of per-item lists of 0/1, same rater count m
    n, m = len(rows), len(rows[0])
    p_yes = sum(sum(r) for r in rows) / (n * m)
    pbar = sum((sum(r) ** 2 + (m - sum(r)) ** 2 - m) / (m * (m - 1)) for r in rows) / n
    pe = p_yes ** 2 + (1 - p_yes) ** 2
    return float("nan") if pe == 1 else (pbar - pe) / (1 - pe)


def boot_ci(vals, it=10000, seed=0):
    rng = random.Random(seed)
    n = len(vals)
    ms = sorted(sum(rng.choice(vals) for _ in range(n)) / n for _ in range(it))
    return ms[int(0.025 * it)], ms[int(0.975 * it) - 1]


def analyze(d, groups, rnd=None):
    if d.get("format") == ROUNDS_FORMAT:
        one, rnd, other = select_round(d, rnd)
        report = analyze(one, groups)
        report["round"] = rnd
        report["dropped"]["other_round"] = other
        return report
    if rnd is not None:
        sys.exit(f"analyze: --round needs a {ROUNDS_FORMAT} export (this one is {d.get('format')!r})")
    if d.get("format") not in FORMATS:
        sys.exit(f"analyze: not a human-rating-yesno export (format {d.get('format')!r}; known {list(FORMATS) + [ROUNDS_FORMAT]})")
    items, kinds = d["item_ids"], d.get("item_kinds", {})
    sets = {"": d["questions"], **d.get("question_sets", {})}
    item_set = set(items)
    qs_of = {i: sets[kinds.get(i, "")] for i in items}
    dropped = {"practice": 0, "unknown_item": 0, "incomplete": 0}
    lab, plays = {}, {}  # rater -> item -> {q: 0/1}; rater -> item -> plays (None when the page did not record plays)
    for r in d["raters"]:
        key = r["rater"] if sum(x["rater"] == r["rater"] for x in d["raters"]) == 1 else f'{r["rater"]}@{r["account"][:6]}'
        lab[key], plays[key] = {}, {}
        for x in r["answers"]:
            if x.get("practice"):
                dropped["practice"] += 1
            elif x["item_id"] not in item_set:
                dropped["unknown_item"] += 1
            elif not all(x["answers"].get(q) in ("yes", "no") for q in qs_of[x["item_id"]]):
                dropped["incomplete"] += 1
            else:
                lab[key][x["item_id"]] = {q: int(x["answers"][q] == "yes") for q in qs_of[x["item_id"]]}
                plays[key][x["item_id"]] = x.get("plays")
    raters = sorted(lab)
    if len(raters) < 2:
        print(f"only {len(raters)} rater(s): agreement needs at least 2")
    report = {"raters": raters, "n_items": len(items), "dropped": dropped, "questions": {}}
    for kind, qs in sets.items():
        k_items = [i for i in items if kinds.get(i, "") == kind]
        if not k_items:
            continue
        for q in qs:
            name = f"{kind}.{q}" if kind else q
            common = [i for i in k_items if all(i in lab[r] for r in raters)]
            res = {"n_items": len(k_items), "n_common_items": len(common),
                   "yes_rate": {r: round(sum(lab[r][i][q] for i in k_items if i in lab[r]) / max(1, sum(i in lab[r] for i in k_items)), 3) for r in raters}}
            if len(raters) >= 2 and common:
                rows = [[lab[r][i][q] for r in raters] for i in common]
                maj = [int(sum(x) * 2 > len(x)) for x in rows]
                res["majority_yes"] = round(sum(maj) / len(maj), 3)
                res["majority_yes_ci95"] = [round(v, 3) for v in boot_ci(maj)]
                res["percent_agreement_all"] = round(sum(len(set(x)) == 1 for x in rows) / len(rows), 3)
                res["fleiss_kappa"] = round(fleiss(rows), 3) if len(raters) > 2 else None
                res["cohen_kappa"] = {f"{x}|{y}": round(cohen([lab[x][i][q] for i in common], [lab[y][i][q] for i in common]), 3)
                                      for x, y in itertools.combinations(raters, 2)}
                if groups:
                    by = defaultdict(list)
                    for i, m in zip(common, maj):
                        by[groups.get(i, "ungrouped")].append(m)
                    res["majority_yes_by_group"] = {g: {"n": len(v), "rate": round(sum(v) / len(v), 3), "ci95": [round(c, 3) for c in boot_ci(v)]}
                                                    for g, v in sorted(by.items())}
            report["questions"][name] = res
    report["plays"] = {}
    for r in raters:
        known = [p for p in plays[r].values() if p is not None]
        if not known:
            report["plays"][r] = None  # v3 export or a page without read-aloud: plays not recorded
            continue
        used = [int(p > 0) for p in known]
        report["plays"][r] = {"items": len(known), "items_with_play": sum(used), "share": round(sum(used) / len(used), 3),
                              "share_ci95": [round(v, 3) for v in boot_ci(used)], "total_plays": sum(known)}
    return report


def selftest():
    ex = {"format": "human-rating-yesno/v4", "questions": ["a"], "question_sets": {"ax": ["f"]},
          "item_ids": ["i1", "i2", "i3", "j1"], "item_kinds": {"j1": "ax"}, "practice_ids": ["p1"],
          "raters": [{"rater": "rater1", "account": "acc1", "answers": [
              {"item_id": "i1", "answers": {"a": "yes"}, "plays": 2}, {"item_id": "i2", "answers": {"a": "no"}, "plays": 0},
              {"item_id": "i3", "answers": {"a": "yes"}, "plays": 0}, {"item_id": "j1", "answers": {"f": "yes"}, "plays": 1},
              {"item_id": "p1", "answers": {"a": "no"}, "plays": 5, "practice": True},
              {"item_id": "zz", "answers": {"a": "no"}, "plays": 0}]},
                     {"rater": "rater2", "account": "acc1", "answers": [
              {"item_id": "i1", "answers": {"a": "yes"}, "plays": 0}, {"item_id": "i2", "answers": {"a": "yes"}, "plays": 0},
              {"item_id": "i3", "answers": {"a": "yes"}, "plays": 0}, {"item_id": "j1", "answers": {"f": "no"}, "plays": 0},
              {"item_id": "p1", "answers": {"a": "yes"}, "plays": 0, "practice": True}]}]}
    r = analyze(ex, {})
    v3 = {"format": "human-rating-yesno/v3", "questions": ["a"], "item_ids": ["i1", "i2"],
          "raters": [{"rater": "rater1", "account": "x", "answers": [{"item_id": "i1", "answers": {"a": "yes"}}, {"item_id": "i2", "answers": {"a": "no"}}]},
                     {"rater": "rater2", "account": "x", "answers": [{"item_id": "i1", "answers": {"a": "yes"}}, {"item_id": "i2", "answers": {"a": "yes"}}]}]}
    r3 = analyze(v3, {})
    v5 = {"format": ROUNDS_FORMAT, "practice_ids": [],
          "rounds": {"R1": {"questions": ["a"], "question_sets": {}, "item_ids": ["h1", "h2"], "item_kinds": {}},
                     "R2": {"questions": ["a", "b"], "question_sets": {}, "item_ids": ["c1", "c2"], "item_kinds": {}}},
          "raters": [{"rater": "rater1", "account": "x", "answers": [
              {"item_id": "h1", "round": "R1", "answers": {"a": "yes"}}, {"item_id": "h2", "round": "R1", "answers": {"a": "no"}},
              {"item_id": "c1", "round": "R2", "answers": {"a": "yes", "b": "no"}}, {"item_id": "c2", "round": "R2", "answers": {"a": "no", "b": "no"}}]},
                     {"rater": "rater2", "account": "x", "answers": [
              {"item_id": "h1", "round": "R1", "answers": {"a": "yes"}}, {"item_id": "h2", "round": "R1", "answers": {"a": "yes"}}]},
                     {"rater": "rater3", "account": "x", "answers": [
              {"item_id": "c1", "round": "R2", "answers": {"a": "yes", "b": "yes"}}, {"item_id": "c2", "round": "R2", "answers": {"a": "no", "b": "no"}}]}]}
    r5 = analyze(v5, {}, "R2")
    cases = [
        ("practice dropped", r["dropped"]["practice"] == 2),
        ("unknown id dropped", r["dropped"]["unknown_item"] == 1),
        ("main question over its 3 items", r["questions"]["a"]["n_common_items"] == 3),
        ("set question named kind.key", r["questions"]["ax.f"]["n_common_items"] == 1),
        ("practice not in yes-rate", r["questions"]["a"]["yes_rate"]["rater1"] == round(2 / 3, 3)),
        ("agreement 2 of 3", r["questions"]["a"]["percent_agreement_all"] == round(2 / 3, 3)),
        ("plays share rater1 2 of 4", r["plays"]["rater1"]["share"] == 0.5 and r["plays"]["rater1"]["total_plays"] == 3),
        ("plays share rater2 0", r["plays"]["rater2"]["share"] == 0.0),
        ("v3 still read", r3["questions"]["a"]["n_common_items"] == 2 and r3["plays"]["rater1"] is None),
        ("v5 one round: its raters and questions only", r5["round"] == "R2" and r5["raters"] == ["rater1", "rater3"]
         and set(r5["questions"]) == {"a", "b"} and r5["questions"]["b"]["percent_agreement_all"] == 0.5),
        ("v5 other rounds' answers counted as dropped", r5["dropped"]["other_round"] == 4),
    ]
    bad = [n for n, ok in cases if not ok]
    print(f"selftest {len(cases) - len(bad)}/{len(cases)}" + (f" FAILED {bad}" if bad else ""))
    return 1 if bad else 0


def main():
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--round")
    ap.add_argument("--json")
    ap.add_argument("--groups")
    a = ap.parse_args()
    d = json.load(open(a.answers))
    groups = json.load(open(a.groups)) if a.groups else {}
    report = analyze(d, groups, a.round)
    print(json.dumps(report, indent=1))
    if a.json:
        json.dump(report, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
