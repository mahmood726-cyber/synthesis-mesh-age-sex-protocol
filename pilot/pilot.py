import collections as C, gzip, json, sys
sys.path.insert(0, "code"); import lib
T = json.load(open("data/frame.json", encoding="utf-8"))
R = {r["pmid"]: r for r in json.load(gzip.open("data/records_pilot.json.gz", "rt", encoding="utf-8"))}
P = {n: t for n, t in T.items() if lib.is_pilot(n)}
out = {"frame_trials": len(T), "pilot_trials": len(P), "main_trials": len(T) - len(P),
       "frame_domains": C.Counter(d for t in T.values() for d in t["domains"])}
links = C.Counter(p for t in T.values() for p in t["pmids"])
out["papers_per_trial"] = C.Counter(min(len(t["pmids"]), 5) for t in P.values())
out["pmids_linked_to_more_than_one_frame_trial"] = sum(links[p] > 1 for p in R)
why = C.Counter(); sel = {}
for n, t in P.items():
    rs = [R[p] for p in t["pmids"] if p in R]
    for r in rs:
        why[lib.eligible_report(r, n, t["completion"]) or "eligible"] += 1
    s = lib.select_report(rs, n, t["completion"])
    if s:
        sel[n] = s
out["link_reasons"] = why
out["selected_trials"] = len(sel)
out["method_by_year"] = {y: C.Counter(s["method"] for s in sel.values() if s["ym"][:4] == y)
                         for y in sorted({s["ym"][:4] for s in sel.values()})}
tab = C.defaultdict(lambda: [0, 0])
for n, s in sel.items():
    for d in P[n]["domains"]:
        for key in (d, s["method"], (s["method"] + " " + d)):
            pass
        for key in (d, s["method"] + "|" + d):
            tab[key][1] += 1
            tab[key][0] += bool(lib.missing(s["mesh"], [d]))
    tab["method|" + s["method"]][1] += 1
    tab["method|" + s["method"]][0] += bool(lib.missing(s["mesh"], P[n]["domains"]))
    tab["ALL"][1] += 1
    tab["ALL"][0] += bool(lib.missing(s["mesh"], P[n]["domains"]))
out["pilot_missing_k_n"] = dict(sorted(tab.items()))
out["no_mesh_at_all"] = sum(not s["mesh"] for s in sel.values())
json.dump(out, open("pilot/pilot_results.json", "w"), indent=1, sort_keys=True)
print(json.dumps(out, sort_keys=True))
with open("data/pilot_missing.tsv", "w", encoding="utf-8") as f:
    for n, s in sorted(sel.items()):
        m = lib.missing(s["mesh"], P[n]["domains"])
        if m:
            f.write("\t".join([n, s["pmid"], s["method"], ",".join(m), str(P[n]["min"]), str(P[n]["max"]), P[n]["sex"],
                               ";".join(x for x in s["mesh"] if x in {"Female","Male","Humans","Adult","Aged","Child","Adolescent","Middle Aged","Young Adult","Child, Preschool","Infant"}), s["title"]]) + "\n")
