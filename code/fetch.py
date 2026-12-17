"""Download registry frame and PubMed records. usage: fetch.py frame|pubmed pilot|main OUTDIR"""
import gzip, json, sys, time, urllib.parse, urllib.request
import lib

UA = {"User-Agent": "research-script"}
CT = "https://clinicaltrials.gov/api/v2/studies"
EF = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
BASE = "AREA[DesignAllocation]RANDOMIZED AND AREA[ReferenceType]DERIVED AND "
ARMS = ["AREA[Sex]FEMALE", "AREA[Sex]MALE", "AREA[MaximumAge]RANGE[MIN, 17 years]",
        "AREA[MinimumAge]RANGE[65 years, MAX]"]


def call(url, data=None):
    for attempt in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=120).read()
        except Exception:
            if attempt == 4:
                raise
            time.sleep(3 * (attempt + 1))


def frame(out):
    trials = {}
    for arm in ARMS:
        token = None
        while True:
            p = {"filter.advanced": BASE + arm, "pageSize": 1000,
                 "fields": "NCTId|Sex|MinimumAge|MaximumAge|ReferencePMID|ReferenceType|PrimaryCompletionDate|HasResults"}
            if token:
                p["pageToken"] = token
            d = json.loads(call(CT + "?" + urllib.parse.urlencode(p)))
            for s in d["studies"]:
                ps = s["protocolSection"]
                nct = ps["identificationModule"]["nctId"]
                el = ps.get("eligibilityModule", {})
                doms = lib.domains(el.get("sex"), el.get("minimumAge"), el.get("maximumAge"))
                pm = sorted({r["pmid"] for r in ps.get("referencesModule", {}).get("references", [])
                             if r.get("type") == "DERIVED" and r.get("pmid")})
                if doms and pm:
                    trials[nct] = {"sex": el.get("sex"), "min": el.get("minimumAge"), "max": el.get("maximumAge"),
                                   "domains": doms, "pmids": pm, "has_results": s.get("hasResults"),
                                   "completion": ps.get("statusModule", {}).get("primaryCompletionDateStruct", {}).get("date")}
            token = d.get("nextPageToken")
            if not token:
                break
    with open(out + "/frame.json", "w", encoding="utf-8") as f:
        json.dump(trials, f, sort_keys=True)
    print("trials", len(trials), "pilot", sum(map(lib.is_pilot, trials)))


def pubmed(part, out):
    with open(out + "/frame.json", encoding="utf-8") as f:
        trials = json.load(f)
    pmids = sorted({p for n, t in trials.items() if lib.is_pilot(n) == (part == "pilot") for p in t["pmids"]}, key=int)
    recs = []
    for i in range(0, len(pmids), 200):
        body = urllib.parse.urlencode({"db": "pubmed", "retmode": "xml", "id": ",".join(pmids[i:i + 200])}).encode()
        recs += lib.parse_xml(call(EF, body))
        time.sleep(0.4)
    with gzip.open(out + "/records_%s.json.gz" % part, "wt", encoding="utf-8") as f:
        json.dump(recs, f)
    print("pmids", len(pmids), "records", len(recs))


def baseline(part, out):
    """Posted baseline measures for trials in this partition that have results."""
    with open(out + "/frame.json", encoding="utf-8") as f:
        trials = json.load(f)
    todo = sorted(n for n, t in trials.items() if t["has_results"] and lib.is_pilot(n) == (part == "pilot"))
    got = {}
    for i in range(0, len(todo), 100):
        d = json.loads(call(CT + "?" + urllib.parse.urlencode({"filter.ids": ",".join(todo[i:i + 100]), "pageSize": 100,
                       "fields": "NCTId|BaselineCharacteristicsModule"})))
        for s in d["studies"]:
            got[s["protocolSection"]["identificationModule"]["nctId"]] = (
                s.get("resultsSection", {}).get("baselineCharacteristicsModule", {}).get("measures", []))
        time.sleep(0.4)
    with gzip.open(out + "/baseline_%s.json.gz" % part, "wt", encoding="utf-8") as f:
        json.dump(got, f)
    print("baseline", len(got), "of", len(todo))


if __name__ == "__main__":
    if sys.argv[1] == "frame":
        frame(sys.argv[3])
    else:
        {"pubmed": pubmed, "baseline": baseline}[sys.argv[1]](sys.argv[2], sys.argv[3])
