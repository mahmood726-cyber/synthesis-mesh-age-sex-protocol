import collections as C, gzip, json, sys, time, urllib.parse
sys.path.insert(0, "code"); import lib, fetch
T = json.load(open("data/frame.json", encoding="utf-8"))
R = {r["pmid"]: r for r in json.load(gzip.open("data/records_pilot.json.gz", "rt", encoding="utf-8"))}
P = {n: t for n, t in T.items() if lib.is_pilot(n)}
link = C.Counter(); base = C.Counter(); flags = []
sel = {}
for n, t in P.items():
    rs = [R[p] for p in t["pmids"] if p in R]
    for r in rs:
        k = len(r["ncts"])
        link["no_number_found" if k == 0 else "two_or_more_numbers" if k > 1 else "one_same" if r["ncts"] == [n] else "one_other"] += 1
    s = lib.select_report(rs, n, t["completion"])
    if s:
        sel[n] = s
todo = sorted(n for n in sel if P[n]["has_results"])
for i in range(0, len(todo), 100):
    d = json.loads(fetch.call(fetch.CT + "?" + urllib.parse.urlencode({"filter.ids": ",".join(todo[i:i+100]), "pageSize": 100,
        "fields": "NCTId|BaselineCharacteristicsModule"})))
    for s in d["studies"]:
        n = s["protocolSection"]["identificationModule"]["nctId"]
        meas = s.get("resultsSection", {}).get("baselineCharacteristicsModule", {}).get("measures", [])
        for dom in P[n]["domains"]:
            total = wrong = 0
            for m in meas:
                title = m.get("title", "")
                is_sex = dom in ("female", "male") and title.startswith("Sex")
                is_age = dom in ("child", "older") and title == "Age, Categorical"
                if not (is_sex or is_age):
                    continue
                for cl in m.get("classes", []):
                    for cat in cl.get("categories", []):
                        name = cat.get("title", "")
                        vals = [float(x["value"]) for x in cat.get("measurements", []) if str(x.get("value", "")).replace(".", "").isdigit()]
                        v = max(vals) if vals else 0
                        total += v
                        bad = {"female": name == "Male", "male": name == "Female",
                               "child": name in ("Between 18 and 65 years", ">=65 years"),
                               "older": name in ("<=18 years", "Between 18 and 65 years")}[dom]
                        wrong += v if bad else 0
            if total == 0:
                base[dom + "|no_usable_baseline"] += 1
            elif wrong == 0:
                base[dom + "|baseline_agrees"] += 1
            else:
                base[dom + "|baseline_has_others"] += 1
                flags.append([n, dom, round(wrong / total, 3), P[n]["min"], P[n]["max"]])
    time.sleep(0.4)
out = {"derived_links_by_trial_numbers_in_record": link, "selected_with_posted_results": len(todo),
       "baseline_vs_eligibility": base, "disagreements": flags}
json.dump(out, open("pilot/pilot_checks.json", "w"), indent=1, sort_keys=True)
print(json.dumps(out, sort_keys=True))
