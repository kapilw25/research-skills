#!/usr/bin/env python3
"""Agreement and yes-rates from an exported human-rating-yesno JSON.

usage: python3 -I analyze.py <answers.json> [--json out.json] [--groups groups.json]

Per question: yes-rate per rater, majority-yes rate with a 95% bootstrap interval over items, Fleiss' kappa over all raters
(items every rater answered), pairwise Cohen's kappa, and raw percent agreement. --groups maps item_id -> group name
(e.g. {"h001": "candidate", "h002": "control"}) and adds per-group majority-yes rates. Standard library only."""
import argparse
import itertools
import json
import random
import sys
from collections import defaultdict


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--json")
    ap.add_argument("--groups")
    a = ap.parse_args()
    d = json.load(open(a.answers))
    if d.get("format") != "human-rating-yesno/v3":
        sys.exit("analyze: not a human-rating-yesno/v3 export")
    qs, items = d["questions"], d["item_ids"]
    groups = json.load(open(a.groups)) if a.groups else {}
    lab = {}  # rater -> item -> q -> 0/1
    for r in d["raters"]:
        key = r["rater"] if sum(x["rater"] == r["rater"] for x in d["raters"]) == 1 else f'{r["rater"]}@{r["account"][:6]}'
        lab[key] = {x["item_id"]: {q: int(x["answers"].get(q) == "yes") for q in qs} for x in x_complete(r["answers"], qs)}
    raters = sorted(lab)
    if len(raters) < 2:
        print(f"only {len(raters)} rater(s): agreement needs at least 2")
    report = {"raters": raters, "n_items": len(items), "questions": {}}
    for q in qs:
        common = [i for i in items if all(i in lab[r] for r in raters)]
        res = {"n_common_items": len(common), "yes_rate": {r: round(sum(v[q] for v in lab[r].values()) / max(1, len(lab[r])), 3) for r in raters}}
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
                res["majority_yes_by_group"] = {g: {"n": len(v), "rate": round(sum(v) / len(v), 3), "ci95": [round(c, 3) for c in boot_ci(v)]} for g, v in sorted(by.items())}
        report["questions"][q] = res
    print(json.dumps(report, indent=1))
    if a.json:
        json.dump(report, open(a.json, "w"), indent=1)


def x_complete(ans, qs):
    return [x for x in ans if all(x["answers"].get(q) in ("yes", "no") for q in qs)]


if __name__ == "__main__":
    main()
