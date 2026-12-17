"""Frozen rules for study 70. Pure functions; no network access."""
import hashlib, math, re
import xml.etree.ElementTree as ET

CHILD_TAGS = {"Infant, Newborn", "Infant", "Child, Preschool", "Child", "Adolescent"}
AGE_TAGS = {"female": {"Female"}, "male": {"Male"}, "child": CHILD_TAGS,
            "older": {"Aged", "Aged, 80 and over"}}
UNIT_YEARS = {"year": 1.0, "month": 1 / 12, "week": 1 / 52.18, "day": 1 / 365.25,
              "hour": 1 / 8766, "minute": 1 / 525960}
EXCLUDE_TYPES = {"Review", "Systematic Review", "Meta-Analysis", "Letter", "Comment",
                 "Editorial", "News", "Published Erratum", "Retraction of Publication",
                 "Retracted Publication", "Clinical Trial Protocol", "Practice Guideline"}
EXCLUDE_TITLE = re.compile(
    r"\bprotocol\b|\brationale\b|\bstudy design\b|\bdesign (and|of)\b|post[- ]?hoc|"
    r"secondary (\w+[- ])?analys[ie]s|\bpooled\b|sub-?group|sub-?analys[ie]s|sub-?stud(y|ies)|"
    r"\bbaseline\b|systematic review|meta-?analys|cost[- ](effective|utility)|\bqualitative\b",
    re.I)
MONTHS = {m: i + 1 for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def years(text):
    """'17 Years' -> 17.0; missing or unreadable -> None."""
    m = re.fullmatch(r"\s*(\d+)\s+(year|month|week|day|hour|minute)s?\s*", text or "", re.I)
    return int(m.group(1)) * UNIT_YEARS[m.group(2).lower()] if m else None


def domains(sex, min_age, max_age):
    """One-sided eligibility groups a trial belongs to."""
    out = []
    if sex == "FEMALE":
        out.append("female")
    if sex == "MALE":
        out.append("male")
    lo, hi = years(min_age), years(max_age)
    if hi is not None and hi < 18:
        out.append("child")
    if lo is not None and lo >= 65:
        out.append("older")
    return out


def is_pilot(nct):
    """Fixed tenth of trials, used for piloting and never in the main sample."""
    return int(hashlib.sha256(nct.encode()).hexdigest()[:8], 16) % 10 == 0


def _text(el):
    return "".join(el.itertext()).strip() if el is not None else ""


def parse_article(a):
    """PubmedArticle element -> dict. Abstract text is scanned for NCT numbers only."""
    mc = a.find("MedlineCitation")
    art = mc.find("Article")
    date = art.find("ArticleDate")
    if date is None:
        date = art.find("Journal/JournalIssue/PubDate")
    y, m = date.findtext("Year"), date.findtext("Month")
    if y is None:
        found = re.search(r"(19|20)\d\d", date.findtext("MedlineDate") or "")
        y = found.group(0) if found else None
    month = MONTHS.get(m, int(m) if m and m.isdigit() else 1)
    acc = set()
    for bank in art.findall("DataBankList/DataBank"):
        if (bank.findtext("DataBankName") or "").lower() == "clinicaltrials.gov":
            acc |= {x.text.strip().upper() for x in bank.findall("AccessionNumberList/AccessionNumber")}
    words = _text(art.find("ArticleTitle")) + " " + " ".join(
        _text(x) for x in art.findall("Abstract/AbstractText"))
    mentioned = {x.upper() for x in re.findall(r"NCT\d{8}", words, re.I)}
    done = mc.find("DateCompleted")
    return {
        "completed": None if done is None else "%s-%s" % (done.findtext("Year"), done.findtext("Month")),
        "pmid": mc.findtext("PMID"),
        "status": mc.get("Status"),
        "method": mc.get("IndexingMethod") or "Manual",
        "ym": None if y is None else "%s-%02d" % (y, month),
        "journal": mc.findtext("MedlineJournalInfo/NlmUniqueID"),
        "title": _text(art.find("ArticleTitle")),
        "types": sorted(_text(x) for x in art.findall("PublicationTypeList/PublicationType")),
        "ncts": sorted(acc | mentioned),
        "mesh": sorted(_text(x) for x in mc.findall("MeshHeadingList/MeshHeading/DescriptorName")),
    }


def parse_xml(data):
    return [parse_article(a) for a in ET.fromstring(data).findall("PubmedArticle")]


def eligible_report(rec, nct, completion):
    """None if the record may represent the trial, else the first reason for exclusion.
    Never looks at MeSH check tags or indexing method."""
    if rec["status"] != "MEDLINE":
        return "not_medline"
    if not rec["mesh"]:
        return "no_mesh"
    if rec["ncts"] != [nct]:
        return "other_or_no_trial_number"
    if EXCLUDE_TYPES & set(rec["types"]):
        return "publication_type"
    if EXCLUDE_TITLE.search(rec["title"]):
        return "title_rule"
    if not completion or rec["ym"] is None:
        return "no_date"
    if rec["ym"] < completion[:7]:
        return "before_completion"
    return None


def select_report(records, nct, completion):
    """Earliest eligible record (publication month, then PMID)."""
    ok = [r for r in records if eligible_report(r, nct, completion) is None]
    return min(ok, key=lambda r: (r["ym"], int(r["pmid"]))) if ok else None


def missing(mesh, doms):
    """Implied domains for which the record has none of the accepted headings."""
    have = set(mesh)
    return [d for d in doms if not AGE_TAGS[d] & have]


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (None, None, None)
    p = k / n
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, mid - half), min(1.0, mid + half))


def verdict(lower, upper):
    if lower > 0.10:
        return "unsafe"
    if upper < 0.05:
        return "safe"
    return "intermediate"


def baseline_contradicts(measures, domain):
    """True if posted baseline counts show a participant outside the one-sided group."""
    outside = {"female": {"Male"}, "male": {"Female"},
               "child": {"Between 18 and 65 years", ">=65 years"},
               "older": {"<=18 years", "Between 18 and 65 years"}}[domain]
    for m in measures:
        title = m.get("title", "")
        wanted = title.startswith("Sex") if domain in ("female", "male") else title == "Age, Categorical"
        if not wanted:
            continue
        for cl in m.get("classes", []):
            for cat in cl.get("categories", []):
                if cat.get("title") not in outside:
                    continue
                for x in cat.get("measurements", []):
                    v = str(x.get("value", ""))
                    if v.isdigit() and int(v) > 0:
                        return True
    return False


def mh_difference(strata, z=1.959963984540054):
    """Mantel-Haenszel risk difference (group 1 minus group 0), Sato variance.
    strata: (events1, n1, events0, n0); strata lacking either group are dropped."""
    num = den = p_sum = q_sum = 0.0
    used = 0
    for a, n1, c, n0 in strata:
        if n1 == 0 or n0 == 0:
            continue
        used += 1
        n = n1 + n0
        num += (a * n0 - c * n1) / n
        den += n1 * n0 / n
        p_sum += (n1 * n1 * c - n0 * n0 * a + n1 * n0 * (n0 - n1) / 2) / (n * n)
        q_sum += (a * (n0 - c) + c * (n1 - a)) / (2 * n)
    if not used:
        return None
    d = num / den
    se = math.sqrt(max(0.0, d * p_sum + q_sum)) / den
    return {"difference": d, "lower": d - z * se, "upper": d + z * se, "strata": used}
