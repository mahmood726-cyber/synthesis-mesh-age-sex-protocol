"""Frozen analysis of study 70. usage: analyze.py pilot|main
'main' computes the outcome and may be run only after PROTOCOL.sha256 verifies."""
import collections as C, csv, gzip, hashlib, json, os, random, sys
import lib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 20261217
YEARS = ("2019", "2020", "2021", "2022")


def path(*p):
    return os.path.join(ROOT, *p)


def check_freeze():
    with open(path("PROTOCOL.sha256"), encoding="utf-8") as f:
        for line in f:
            digest, name = line.split()
            with open(path(name.lstrip("*")), "rb") as g:
                if hashlib.sha256(g.read()).hexdigest() != digest:
                    sys.exit("freeze check failed: " + name)


def load(name):
    with gzip.open(path("data", name), "rt", encoding="utf-8") as f:
        return json.load(f)


def build(trials, records, baseline, part):
    """One row per trial with a selected report; also the exclusion counts."""
    by_pmid = {r["pmid"]: r for r in records}
    rows, flow = [], C.Counter()
    for nct, t in sorted(trials.items()):
        if lib.is_pilot(nct) != (part == "pilot"):
            continue
        flow["trials"] += 1
        doms = [d for d in t["domains"] if not lib.baseline_contradicts(baseline.get(nct, []), d)]
        flow["domains_dropped_by_baseline"] += len(t["domains"]) - len(doms)
        if not doms:
            flow["trial_dropped_by_baseline"] += 1
            continue
        rec = lib.select_report([by_pmid[p] for p in t["pmids"] if p in by_pmid], nct, t["completion"])
        if rec is None:
            flow["no_eligible_report"] += 1
            continue
        miss = lib.missing(rec["mesh"], doms)
        rows.append({"nct": nct, "pmid": rec["pmid"], "year": rec["ym"][:4], "method": rec["method"],
                     "completed": rec["completed"], "journal": rec["journal"], "domains": doms,
                     "missing": miss, "miss": bool(miss), "links": len(t["pmids"]),
                     "confirmed": bool(baseline.get(nct))})
    flow["selected"] = len(rows)
    return rows, flow


def prop(rows):
    k = sum(r["miss"] for r in rows)
    p, lo, hi = lib.wilson(k, len(rows))
    return {"k": k, "n": len(rows), "p": p, "lower": lo, "upper": hi}


def contrast(rows, group1, keys):
    strata = C.defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        if r["year"] not in YEARS:
            continue
        i = 0 if r["method"] in group1 else 2 if r["method"] == "Manual" else None
        if i is None:
            continue
        for key in keys(r):
            strata[key[0]][i] += key[1]
            strata[key[0]][i + 1] += 1
    return lib.mh_difference(list(strata.values()))


def by_trial(*fields):
    return lambda r: [(tuple(r[f] for f in fields) + ("+".join(r["domains"]),), int(r["miss"]))]


def era(r):
    d = r["completed"] or ""
    return "before_2022_04" if d < "2022-04" else "2022_04_to_2024_03" if d < "2024-04" else "from_2024_04"


def summarise(rows):
    methods = ("Automated", "Manual", "Curated")
    domains = ("female", "male", "child", "older")
    primary = prop([r for r in rows if r["method"] == "Automated"])
    out = {
        "primary_automated": primary,
        "verdict": None if not primary["n"] else lib.verdict(primary["lower"], primary["upper"]),
        "coprimary_automated_minus_manual_2019_2022": contrast(rows, {"Automated"}, by_trial("year")),
        "sens_algorithm_all_minus_manual_2019_2022": contrast(rows, {"Automated", "Curated"}, by_trial("year")),
        "sens_within_journal_year": contrast(rows, {"Automated"}, by_trial("journal", "year")),
        "by_method": {m: prop([r for r in rows if r["method"] == m]) for m in methods},
        "all_reports": prop(rows),
        "by_method_domain": {},
        "automated_single_linked_paper": prop([r for r in rows if r["method"] == "Automated" and r["links"] == 1]),
        "automated_with_posted_baseline": prop([r for r in rows if r["method"] == "Automated" and r["confirmed"]]),
        "automated_by_indexing_date": {e: prop([r for r in rows if r["method"] == "Automated" and era(r) == e])
                                       for e in ("before_2022_04", "2022_04_to_2024_03", "from_2024_04")},
        "method_by_year": {y: dict(C.Counter(r["method"] for r in rows if r["year"] == y))
                           for y in sorted({r["year"] for r in rows})},
    }
    for m in methods:
        for d in domains:
            sub = [dict(r, miss=d in r["missing"]) for r in rows if r["method"] == m and d in r["domains"]]
            out["by_method_domain"][m + "|" + d] = prop(sub)
    return out


def human_sheet(rows, out_dir):
    """40 random reports lacking a tag (20 automated, 20 manual), method not shown."""
    rng = random.Random(SEED)
    pick = []
    for m in ("Automated", "Manual"):
        pool = [r for r in rows if r["method"] == m and r["miss"]]
        pick += rng.sample(pool, min(20, len(pool)))
    rng.shuffle(pick)
    with open(os.path.join(out_dir, "sheet.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item", "link", "group_from_registry", "results_from_trial_participants_yes_no",
                    "paper_shows_they_are_this_group_yes_no", "note"])
        for i, r in enumerate(pick, 1):
            w.writerow([i, "https://pubmed.ncbi.nlm.nih.gov/%s/" % r["pmid"], " and ".join(r["missing"]), "", "", ""])


def main(part):
    if part == "main":
        check_freeze()
    with open(path("data", "frame.json"), encoding="utf-8") as f:
        trials = json.load(f)
    rows, flow = build(trials, load("records_%s.json.gz" % part), load("baseline_%s.json.gz" % part), part)
    out_dir = path("results" if part == "main" else "pilot")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "results_%s.json" % part), "w", encoding="utf-8") as f:
        json.dump(dict(summarise(rows), flow=flow), f, indent=1, sort_keys=True)
    with open(os.path.join(out_dir, "trials_%s.tsv" % part), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["nct", "pmid", "year", "method", "completed", "journal", "domains", "missing"])
        for r in rows:
            w.writerow([r["nct"], r["pmid"], r["year"], r["method"], r["completed"], r["journal"],
                        ",".join(r["domains"]), ",".join(r["missing"])])
    if part == "main":
        os.makedirs(path("human_check"), exist_ok=True)
        human_sheet(rows, path("human_check"))
    print(json.dumps(dict(summarise(rows), flow=flow), sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1])
