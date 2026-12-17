import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "code"))
import lib, analyze

XML = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation Status="MEDLINE" IndexingMethod="Automated">
<PMID>5</PMID><DateCompleted><Year>2021</Year><Month>03</Month><Day>01</Day></DateCompleted>
<Article><Journal><JournalIssue><PubDate><Year>2020</Year><Month>Jun</Month></PubDate></JournalIssue></Journal>
<ArticleTitle>A trial in girls.</ArticleTitle>
<Abstract><AbstractText>Registered NCT00000001.</AbstractText></Abstract>
<PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList></Article>
<MedlineJournalInfo><NlmUniqueID>J1</NlmUniqueID></MedlineJournalInfo>
<MeshHeadingList><MeshHeading><DescriptorName>Female</DescriptorName></MeshHeading></MeshHeadingList>
</MedlineCitation></PubmedArticle></PubmedArticleSet>"""


def rec(**kw):
    r = lib.parse_xml(XML)[0]
    r.update(kw)
    return r


def test_ages_and_domains():
    assert lib.years("18 Months") == 1.5
    assert lib.years(None) is None
    assert lib.domains("FEMALE", None, "17 Years") == ["female", "child"]
    assert lib.domains("ALL", "65 Years", None) == ["older"]
    assert lib.domains("ALL", "64 Years", "18 Years") == []
    assert lib.domains("MALE", "0 Days", None) == ["male"]


def test_pilot_partition_is_fixed_tenth():
    ids = ["NCT%08d" % i for i in range(20000)]
    assert 0.09 < sum(map(lib.is_pilot, ids)) / len(ids) < 0.11


def test_parse_stores_no_abstract():
    r = rec()
    assert r["method"] == "Automated" and r["ym"] == "2020-06" and r["completed"] == "2021-03"
    assert r["ncts"] == ["NCT00000001"] and "abstract" not in r
    assert lib.parse_xml(XML.replace(b' IndexingMethod="Automated"', b""))[0]["method"] == "Manual"


def test_report_rules_ignore_tags():
    n = "NCT00000001"
    assert lib.eligible_report(rec(), n, "2019-01") is None
    assert lib.eligible_report(rec(ncts=[n, "NCT00000002"]), n, "2019-01") == "other_or_no_trial_number"
    assert lib.eligible_report(rec(title="Protocol of a trial"), n, "2019-01") == "title_rule"
    assert lib.eligible_report(rec(types=["Review"]), n, "2019-01") == "publication_type"
    assert lib.eligible_report(rec(), n, "2020-07") == "before_completion"
    assert lib.eligible_report(rec(mesh=[]), n, "2019-01") == "no_mesh"
    a, b = rec(pmid="9", ym="2020-01"), rec(pmid="3", ym="2020-02")
    assert lib.select_report([b, a], n, "2019-01")["pmid"] == "9"


def test_missing():
    assert lib.missing(["Female", "Adolescent"], ["female", "child"]) == []
    assert lib.missing(["Humans"], ["female", "older"]) == ["female", "older"]
    assert lib.missing(["Aged, 80 and over"], ["older"]) == []


def test_baseline():
    m = [{"title": "Sex: Female, Male", "classes": [{"categories": [
        {"title": "Female", "measurements": [{"value": "10"}]},
        {"title": "Male", "measurements": [{"value": "0"}]}]}]}]
    assert not lib.baseline_contradicts(m, "female")
    assert lib.baseline_contradicts(m, "male")
    assert not lib.baseline_contradicts([], "child")


def test_intervals_and_verdict():
    p, lo, hi = lib.wilson(10, 100)
    assert abs(lo - 0.05523) < 1e-4 and abs(hi - 0.17437) < 1e-4
    assert lib.wilson(0, 0) == (None, None, None)
    assert lib.verdict(0.11, 0.2) == "unsafe" and lib.verdict(0.01, 0.04) == "safe"
    assert lib.verdict(0.04, 0.11) == "intermediate"


def test_mh_single_stratum_equals_wald():
    r = lib.mh_difference([(10, 100, 5, 100), (3, 4, 0, 0)])
    assert r["strata"] == 1 and abs(r["difference"] - 0.05) < 1e-12
    half = 1.959963984540054 * math.sqrt(0.001375)
    assert abs(r["upper"] - 0.05 - half) < 1e-12


def test_build_one_row_per_trial():
    n = next("NCT%08d" % i for i in range(1, 99) if not lib.is_pilot("NCT%08d" % i))
    t = {n: {"domains": ["female"], "pmids": ["5"], "completion": "2019-01", "has_results": False}}
    rows, flow = analyze.build(t, [rec(ncts=[n])], {}, "main")
    assert len(rows) == 1 and rows[0]["miss"] is False and flow["selected"] == 1
    assert analyze.build(t, [rec(ncts=[n])], {}, "pilot")[0] == []
