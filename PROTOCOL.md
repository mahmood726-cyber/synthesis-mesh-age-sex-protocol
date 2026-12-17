# Study 70. Protocol (frozen before the main-sample outcome was computed), 17 December 2026

## Title (same whatever the result)
Age and sex tags in PubMed records of randomised trials with one-sided eligibility, by indexing method: a registry-linked cross-sectional study.

## Question
When a registry record says a randomised trial was open only to women, only to men, only to people under 18, or only to people 65 and over, does the PubMed record of its results carry the matching MeSH check tag, and does this differ between automated and manual indexing?

## Prior work (searched 17 December 2026: PubMed connector, web search; not Embase, Scholar or OSF)
No study comparing check tags with registry eligibility was found. Closest: a 20-record comparison of the Medical Text Indexer with human indexing (PMID 37483360); the effect of automated indexing on the human-studies filter (PMID 39975499); missed concepts in algorithmic indexing (PMID 39975491); age search strategies built on MEDLINE (https://pmc.ncbi.nlm.nih.gov/articles/PMC1794003/). "Not found" is not proof of absence.

## Indexing facts the design rests on
- IndexingMethod is absent for fully human indexing, "Automated" for algorithmic terms, "Curated" for algorithmic terms reviewed, and possibly changed, by a person (https://www.nlm.nih.gov/bsd/indexfaq.html). All MEDLINE journals were indexed automatically from April 2022; MTIX replaced MTIA in April 2024 (https://www.nlm.nih.gov/pubs/techbull/ma24/ma24_mtix.html).
- NLM says about one third of automatically indexed articles are also curated, and names clinical trials among those selected. Automated records of trials are therefore a remainder that was not picked for review.
- IndexingMethod describes MeSH indexing. Check tags are MeSH headings; we assume the attribute covers them. No NLM page read states this separately.
- Human indexing rules (archived course pages, https://wayback.archive-it.org/org-350/20240816211301/https://www.nlm.nih.gov/bsd/indexing/training/CHK_010.html and CHK_030, CHK_050): check tags are added even if the group is only mentioned; every applicable age group is tagged; age is not assumed when not stated; sex tags are used even when the concept is inherently male or female.

## Data
- Frame: ClinicalTrials.gov API v2, randomised trials with at least one reference of type DERIVED and one-sided eligibility (data/frame.json, retrieved 17 December 2026, frozen; 18,973 trials).
- PubMed efetch XML for the DERIVED PMIDs. Posted baseline tables where results exist. Abstract text is read in memory only to find NCT numbers and is not stored.

## Sample
Census of the main partition: all frame trials except the pilot tenth (SHA-256 of the NCT number, first 8 hex digits, divisible by 10). 17,111 trials. No sampling. Seed 20261217 is used only to draw the human-check records.

## Eligibility groups
female (sex FEMALE); male (sex MALE); child (maximum age under 18 years); older (minimum age 65 years or more). A trial may be in two. A group is dropped for a trial whose posted baseline shows any participant outside it.

## One report per trial (rule in code/lib.py; uses neither check tags nor indexing method)
MEDLINE status with MeSH headings; the only ClinicalTrials.gov number in the data-bank field, title or abstract is this trial's; not a review, meta-analysis, letter, comment, editorial, erratum, retraction, guideline or protocol publication type; title does not mark protocol, design, rationale, post hoc, secondary, pooled, subgroup, substudy, baseline, systematic review, meta-analysis, cost or qualitative work; published in or after the primary completion month. Earliest such record.

## Outcome
The report lacks all headings accepted for at least one of the trial's groups: female "Female"; male "Male"; child any of "Infant, Newborn", "Infant", "Child, Preschool", "Child", "Adolescent"; older "Aged" or "Aged, 80 and over".

## Estimands
1. Primary: proportion of automated-indexed reports lacking an implied tag (all publication years), Wilson 95% interval.
2. Co-primary: automated minus manual, publication years 2019 to 2022, Mantel-Haenszel risk difference within publication year by eligibility-group strata, Sato variance. A difference is claimed only if the interval excludes 0. It is descriptive: method was not randomly assigned.

## Decision rule (primary only; written before any pilot record was examined, pilot/THRESHOLD_fixed_before_pilot.md)
"Filters unsafe" if the lower 95% limit exceeds 10%; "safe" if the upper limit is below 5%; otherwise "intermediate". Reason: 95% sensitivity is the usual minimum asked of a high-sensitivity search filter; below 90% more than one trial in ten is lost by one click.

## Secondary (all reported)
Proportions for curated, manual and all reports; method by eligibility group; (automated plus curated) minus manual, 2019 to 2022, which is less affected by the selection of records for curation; difference within journal-by-year strata; automated reports of trials with a single linked paper; with posted baseline; automated by date indexing was completed (before April 2022, April 2022 to March 2024, from April 2024); method by year; exclusion counts.

## Human check (about 30 minutes, owner or a named person; no AI entries)
40 random reports lacking a tag, 20 automated and 20 manual, shuffled, method not shown on the sheet (human_check/sheet.csv). For each: (a) does it report results from participants in the trial? (b) does the paper (title, abstract or free full text) show they are of the registry group? About 45 seconds each. Report both fractions with intervals, and the primary proportion multiplied by the fraction passing both, as a sensitivity figure. The checker can see the indexing on the PubMed page, so blinding is partial.

## Pilot (excluded tenth; disclosed because it was seen before freezing)
1,862 trials, 1,195 with a selected report. Lacking a tag: automated 17/243 (7.0%, 4.4 to 10.9), manual 10/596 (1.7%), curated 2/356 (0.6%). Year-by-group difference 2019 to 2022: 1.3 points (-3.7 to 6.4), much smaller than the crude gap. Expected verdict is therefore "intermediate". The threshold was not changed. The baseline exclusion, the co-primary contrast and the secondary list were fixed after the pilot.

## Analysis steps
`python code/fetch.py pubmed main data`, `python code/fetch.py baseline main data`, `python code/analyze.py main` (stops unless PROTOCOL.sha256 verifies). A second implementation written from this protocol must reproduce the counts before drafting. Reporting: STROBE.

## Limits
- Current registry eligibility and current PubMed indexing; either may have changed. Retrieved once.
- Trials without a PubMed-linked NCT number are not covered; linkage depends on authors and journals.
- The report rule is automatic; some selected papers will not be main results, and some will concern other people (caregivers, staff) or laboratory work.
- A missing tag is not always an indexing error: the paper may not state the group. It is still missed by the filter.
- Manual records are older; the automated-manual contrast mixes method with time and journal even after stratification. Curated records were selected.
- One registry; MEDLINE only; only the two one-sided sex groups and two age extremes.
- Publication filters combine tags in ways not tested here (for example full PubMed filter strings).
