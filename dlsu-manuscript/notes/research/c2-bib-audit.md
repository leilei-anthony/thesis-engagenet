# C2: Bibliography audit against the source policy (2026-12-02)

Scope: all 67 keys cited in the top-level `dlsu-manuscript/*.tex` files (grep of `\cite`/`\citeA`). Every cited key exists in `myreferences.bib`, and every bib entry is cited, so there are no orphans in either direction. Policy used: prefer 2021+ journals or top venues; classics only as method origins; preprints only if no peer-reviewed version exists, and labeled.

## Summary

- **No preprint has a peer-reviewed version that I could find.** I checked Goyal 2026 (arXiv 2606.21861), Wang 2025 (2506.10334), Vedernikov 2025 (2511.14749), Brkic 2025 (2509.14769) and Gupta 2016 (DAiSEE, 1609.01885). Their arXiv pages carry no journal reference, and web searches turned up no published version. Goyal 2026 is listed on arXiv as "a non-archival paper at the CV4Edu Workshop, CVPR 2026", which is not a peer-reviewed archival version. All five can stay, labeled as preprints.
- **Singh 2023 and Abedi & Khan are already cited in their published versions.** Singh 2023 is ICMI '23, pp. 174-182, DOI 10.1145/3577190.3614164; the arXiv page 2302.00431 shows no journal reference, but the ACM metadata matches. Abedi & Khan 2024 (ST-GCN) is a Springer LNCS chapter at ICPR 2024, pp. 321-338. The "bag of states" paper is in Multimedia Systems (Springer), DOI 10.1007/s00530-023-01244-1. No update is needed for any of these.
- **Wording gap:** the chapter text labels Goyal, Wang and Vedernikov as preprints. It does not label Brkic 2025 (ch. 1 line 27, ch. 5 line 88, ch. 2 line 148). Add the label there.
- **The older sources are mostly fine, but five need a 2021+ supplement.** These are Whitehill 2014, Bosch 2016, Monkaresi 2017, D'Mello 2015 (all used for current-state claims in the opening of ch. 2), and Korbar 2019 (whose claim is still reasonable as a method origin). I verified three supplements: Mandia et al. 2023 (Multimedia Tools and Applications), Karimah & Hasegawa 2022 (Smart Learning Environments) and Zhi et al. 2021 (MGSampler, ICCV).
- **Venue check for 2021+ entries:** 10 journals or top venues and 6 workshop or lesser venues (listed below). Teotia 2024 (ICDMW workshop), Wu 2024 (CVPRW), Vedernikov 2024 (CVPRW) and Abedi 2021 (CRV) are fine but should not carry a "top venue" claim. Selim 2022 is IEEE Access, which is on the policy's journal list.
- **Metadata gaps:** 10 entries lack a DOI or pages (table in the last section). One factual conflict to check: the EngageWild size in the dataset table (195 videos, 78 subjects) differs from a search snippet of the arXiv version of Kaur 2018 (102 videos, 75 subjects).
- I could not open Springer pages (redirect to login), dblp (bot block) or Semantic Scholar (HTTP 429 for most calls). Verification used arXiv pages, Crossref and the CVF/Google listings that came up in searches.

## Audit table

Venue types: J = journal, TC = top conference, OC = other conference, W = workshop, P = preprint, T = thesis, S = web or software, G = government document, B = book. "Origin" means method origin or classic. Status labels: **Keep-O** = Keep (method origin or classic); **Keep-21** = Keep (2021+ reputable).

| Key | Year | Venue | Type | Policy status | Used for | Action |
|---|---|---|---|---|---|---|
| fredricks2004 | 2004 | Review of Educational Research | J | Origin (engagement construct, three dimensions) | Defines engagement (ch. 1 line 23; glossary) | Keep-O |
| singh2023 | 2023 | ICMI '23 (ACM) | TC | 2021+ top venue; arXiv 2302.00431 is the preprint, bib cites the ACM version | EngageNet dataset, baselines, partition | Keep-21 |
| gupta2016 | 2016 | arXiv 1609.01885 | P | Dataset origin; no peer-reviewed version found | DAiSEE dataset | Keep-O, label as preprint in the text where first cited |
| russell2003 | 2003 | Psychological Review | J | Origin (core affect) | Emotion theory background | Keep-O |
| scherer2005 | 2005 | Social Science Information | J | Origin (emotion definition) | Emotion definition | Keep-O |
| pekrun2002 | 2002 | Educational Psychologist | J | Origin (academic emotions) | Academic emotions | Keep-O |
| barrett2019 | 2019 | Psychological Science in the Public Interest | J | Review, pre-2021, not a method origin | Caveat on inferring emotion from faces | Keep-O (classic review; no supplement needed) |
| dmello2017 | 2017 | Educational Psychologist | J | Pre-2021 conceptual framework | Automated measurement of engagement (ch. 2 line 67) | Keep-O |
| dmello2013 | 2013 | Journal of Educational Psychology | J | Pre-2021 meta-analysis | Glossary support for academic affect | Keep-O |
| ekman1978 | 1978 | Consulting Psychologists Press | B | Origin (FACS) | Action units, ch. 2 line 81 | Keep-O |
| wang2016 | 2016 | ECCV | TC | Origin (segment-based positional sampling) | Positional sampling origin (ch. 2 lines 99, 148, 199) | Keep-O |
| karpathy2014 | 2014 | CVPR | TC | Origin (early/late fusion of frames) | How to combine frames (ch. 2 line 199) | Keep-O (origin of the fusion comparison) |
| ng2015 | 2015 | CVPR | TC | Origin (max-pool vs LSTM over frames) | Same sentence as above | Keep-O |
| junejo2011 | 2011 | IEEE TPAMI | J | Origin (temporal self-similarity matrix) | One sentence on self-similarity (ch. 2 line 199) | Keep-O (decide whether this sentence is needed; it is the weakest link to the thesis) |
| korbar2019 | 2019 | ICCV | TC | Origin (content-based clip scoring) | SCSampler as the content-based example (ch. 2 line 101, 148) | Supplement: add Zhi et al. 2021 (MGSampler, below). Add DOI. |
| brkic2025 | 2025 | arXiv 2509.14769 (v2 Mar 2026) | P | Preprint; no published version found | Frame sampling matters for small VLMs (ch. 1, 5, 2) | Keep-21 as preprint; add the label in text |
| killick2012 | 2012 | JASA | J | Origin (PELT) | Named changepoint method | Keep-O |
| adams2007 | 2007 | arXiv 0710.3742 | P | Origin (BOCPD); arXiv is the standard citation | BOCPD method | Keep-O (label as origin) |
| truong2020 | 2020 | Signal Processing | J | Review (just before 2021), used as method source | Changepoint definition, window sliding (Section 5.2.1) | Keep-O |
| lugaresi2019 | 2019 | arXiv 1906.08172; also CVPR 2019 CV4ARVR workshop under another title | P / W | Software origin. A workshop version exists: "MediaPipe: A Framework for Perceiving and Processing Reality", author list without Grundmann | Feature extraction | Keep-O. Optional: switch to the workshop version, or keep arXiv and note it is the tool paper. Not verified: page numbers of the workshop version. |
| qin2020 | 2020 | Pattern Recognition | J | Origin (U2-Net, used by rembg) | Background removal | Keep-O |
| rembg | n.d. | GitHub | S | Software | Background removal tool | Keep (software; add access year) |
| chawla2002 | 2002 | JAIR | J | Origin (SMOTE) | Oversampling | Keep-O |
| hochreiter1997 | 1997 | Neural Computation | J | Origin (LSTM) | LSTM | Keep-O |
| cortes1995 | 1995 | Machine Learning | J | Origin (SVM) | SVM classifier | Keep-O |
| breiman2001 | 2001 | Machine Learning | J | Origin (random forest) | Random forest | Keep-O |
| loshchilov2019 | 2019 | ICLR | TC | Origin (AdamW) | Optimizer | Keep-O |
| pedregosa2011 | 2011 | JMLR | J | Software origin | scikit-learn | Keep-O |
| paszke2019 | 2019 | NeurIPS | TC | Software origin | PyTorch | Keep-O |
| mcnemar1947 | 1947 | Psychometrika | J | Origin (McNemar test) | Paired test | Keep-O |
| demsar2006 | 2006 | JMLR | J | Classic methodology | Classifier comparison | Keep-O |
| dror2017 | 2017 | TACL | J | Pre-2021 methodology | Replicability analysis | Keep-O |
| dietterich1998 | 1998 | Neural Computation | J | Origin (McNemar for classifier comparison) | Choice of test | Keep-O |
| holm1979 | 1979 | Scandinavian J. Statistics | J | Origin (Holm correction) | Multiple comparison correction | Keep-O |
| efron1993 | 1993 | Chapman & Hall | B | Origin (bootstrap) | Bootstrap CIs | Keep-O |
| lakens2017 | 2017 | Soc. Psych. and Personality Science | J | Methodology | Equivalence tests | Keep-O |
| chicco2020 | 2020 | BMC Genomics | J | Methodology (MCC) | Metric choice | Keep-O |
| ra10173 | 2012 | Official Gazette (Philippines) | G | Law | Data privacy | Keep (government document) |
| ched2020 | 2020 | CHED (Philippines) | G | Government memorandum | Flexible learning context | Keep (government document) |
| dmello2015 | 2015 | ACM Computing Surveys | J | Pre-2021 review used for a numeric claim: "90 systems, 85%, 9.83%" (ch. 2 line 24) | Multimodal affect detection | Supplement: add Mandia 2023 or Karimah 2022 (below) for current multimodal/video engagement reviews |
| whitehill2014 | 2014 | IEEE TAC | J | Pre-2021 empirical, used as current evidence ("a few frames may contain most of it", ch. 2 lines 26, 213; ch. 1) | Frame-average prediction r = 0.85 | Supplement: keep as the origin of the single-frame finding, add a 2021+ review (Karimah 2022 or Mandia 2023) |
| bosch2016 | 2016 | ACM TiiS | J | Pre-2021 empirical, used for "detection outside the lab" (ch. 2 line 26) | Classroom video affect detection | Supplement: same reviews, or replace with a 2021+ field study (not found yet) |
| monkaresi2017 | 2017 | IEEE TAC | J | Pre-2021 empirical (face + heart rate) | Same sentence | Supplement or Drop: the claim is minor; if cut, nothing is lost |
| kaur2018 | 2018 | DICTA (IEEE) | OC | Dataset origin (EngageWild) and MIL example | Dataset table, ch. 2 lines 50, 61, 174, 185 | Keep-O; fix metadata (DOI 10.1109/DICTA.2018.8615851, pp. 1-8, Crossref). Check EngageWild counts (see Could not confirm). |
| wu2024cmose | 2024 | CVPRW | W | 2021+ workshop (main CVPR workshop) | CMOSE dataset | Keep-21 (workshop; do not describe as "top venue") |
| zhao2025 | 2025 | ICCV 2025 | TC | 2021+ top venue (CVF listing confirmed) | RAER dataset and CLIP-CAER | Keep-21; add pages/DOI |
| baltrusaitis2018 | 2018 | IEEE FG 2018 | TC | Tool origin (OpenFace 2.0) | Feature toolkit | Keep-O |
| liao2021 | 2021 | Applied Intelligence 51(10):6609-6621 | J | 2021+ journal, Crossref matches | Engagement model | Keep-21 |
| abedi2021 | 2021 | CRV 2021 | OC | 2021+ conference, Crossref matches (pp. 151-157) | ResNet + TCN; webcam as sensor (ch. 2 line 28) | Keep-21 (not a top venue) |
| mehta2022 | 2022 | Applied Intelligence 52:13803-13823 | J | 2021+ journal, Crossref matches | 3D DenseNet model | Keep-21 |
| selim2022 | 2022 | IEEE Access 10:99573-99583 | J | 2021+ journal, Crossref matches | DAiSEE 67.5% accuracy | Keep-21 |
| vedernikov2024 | 2024 | CVPRW 2024 | W | 2021+ workshop; Crossref gives pp. 4723-4732 (missing in bib) | TCCT-Net on EngageNet | Keep-21; add pages |
| abedi2024stgcn | 2024 | ICPR 2024, Springer LNCS (Crossref: book-chapter, Kolkata, issued 2024-12-02) | TC | 2021+ conference; metadata matches; arXiv 2403.17175 is a preprint of the same work | ST-GCN on EngageNet | Keep-21 |
| cai2023marlin | 2023 | CVPR 2023 | TC | 2021+ top venue | MARLIN features | Keep-21 |
| cheng2024 | 2024 | NeurIPS 37 | TC | 2021+ top venue (DOI in bib not independently checked) | Emotion-LLaMA | Keep-21 |
| teotia2024 | 2024 | ICDM Workshops 2024, pp. 496-502 (Crossref) | W | 2021+ workshop; Crossref matches | VLMs on classroom images | Keep-21 (workshop) |
| wang2025vlm | 2025 | arXiv 2506.10334 | P | Preprint; arXiv and Semantic Scholar list no venue | VLM academic expressions | Keep-21 as preprint (already labeled in ch. 2) |
| goyal2026 | 2026 | arXiv 2606.21861 (20 Jun 2026) | P | Preprint; non-archival CV4Edu Workshop, CVPR 2026 | Zero-shot VLMs on DAiSEE | Keep-21 as preprint (labeled) |
| vedernikov2025 | 2025 | arXiv 2511.14749 (18 Nov 2025) | P | Preprint; no journal ref | VLM label refinement | Keep-21 as preprint (labeled) |
| tang2025aks | 2025 | CVPR 2025, pp. 29118-29128 (Crossref) | TC | 2021+ top venue, matches | Keyframe sampling for long video | Keep-21 |
| meng2019 | 2019 | ICIP 2019 | OC | Origin (frame attention) | Learned frame weighting | Keep-O (add DOI) |
| abedi2024bag | 2024 | Multimedia Systems 30(47) | J | 2021+ journal; DOI/title/date confirmed in search listing, volume/article number not independently checked (Springer page blocked) | Bag-of-states, order not needed | Keep-21 |
| das2024 | 2024 | Applied Intelligence 54(2):2261-2276 | J | 2021+ journal, Crossref matches | Frame-level engagement | Keep-21 |
| resurreccion2024 | 2024 | DLSU master's thesis | T | Local thesis; closest prior work | Frame selection comparison | Keep (thesis; cite as unpublished) |
| sityar2026icce | 2026 | ICCE 2026 | OC | Self-citation, "accepted for presentation" (not verifiable) | Preliminary study | Keep (self) |
| sityar2026persuasive | 2026 | PERSUASIVE 2026, Springer LNCS | OC | Self-citation, DOI in bib not independently checked | Sensitivity analysis | Keep (self) |
| carandang2026tencon | 2026 | IEEE TENCON 2026 | OC | Self-citation, "accepted" (not verifiable) | Quantum vs classical ML | Keep (self) |

Notes: the policy asks for a reason when a citation is an older empirical source. Karpathy 2014 and Ng 2015 report numbers (59.3 to 60.9; 71.7 vs 72.1) as evidence about frame combination, so they act as method-origin comparisons rather than current-state claims. Their use is defensible under the "origin" rule if the sentence is framed that way.

## Verified supplements

| Replaces or supplements | Source | Venue and type | Metadata verified | What it supports |
|---|---|---|---|---|
| dmello2015, whitehill2014, bosch2016, monkaresi2017 | Mandia, S., Mitharwal, R., Singh, K. (2023), "Automatic student engagement measurement using machine learning techniques: A literature study of data and methods", Multimedia Tools and Applications 83, 49641-49672, DOI 10.1007/s11042-023-17534-9 | J, 2021+ | Crossref record (title, container, volume, pages, issued 2023-10-28). Author list as returned: three authors; check on the publisher page. | Current review of datasets and methods for video engagement measurement |
| same | Karimah, S. N., and Hasegawa, S. (2022), "Automatic engagement estimation in smart education/learning settings: a systematic review of engagement definitions, datasets, and methods", Smart Learning Environments 9(1), 31, DOI 10.1186/s40561-022-00212-y | J, 2021+ | Crossref record (title, authors, volume, issue, article number, issued 2022-11-12) | Same claim. I read only the Crossref metadata, not the text, so I cannot attribute any specific finding to it. |
| korbar2019 | Zhi, Y., Tong, Z., Wang, L., Wu, G. (2021), "MGSampler: An Explainable Sampling Strategy for Video Action Recognition", ICCV 2021, pp. 1513-1522 | TC, 2021+ | CVF listing returned by search (title, authors, pages); the CVF page itself returned 403 and the DOI is not verified. Motion-guided sampler: selects frames where motion is concentrated, which is close to the thesis's velocity-peak rule. | A 2021+ source for content-based frame selection |

For Whitehill's "few frames carry most of the information" claim I did not find a clearly equivalent 2021+ empirical source in this pass, so the supplement is a review that frames the area, not a replacement for the finding.

## Suggested BibTeX (built only from verified fields)

```bibtex
@article{mandia2023,
  author  = {Mandia, Sandeep and Mitharwal, Rajendra and Singh, Kuldeep},
  title   = {Automatic Student Engagement Measurement Using Machine Learning Techniques: A Literature Study of Data and Methods},
  journal = {Multimedia Tools and Applications},
  year    = {2023},
  volume  = {83},
  pages   = {49641--49672},
  doi     = {10.1007/s11042-023-17534-9}
}
% author list: verify the full list on the publisher page (Crossref returned three names).

@article{karimah2022,
  author  = {Karimah, Shofiyati Nur and Hasegawa, Shinobu},
  title   = {Automatic Engagement Estimation in Smart Education/Learning Settings: A Systematic Review of Engagement Definitions, Datasets, and Methods},
  journal = {Smart Learning Environments},
  year    = {2022},
  volume  = {9},
  number  = {1},
  pages   = {31},
  doi     = {10.1186/s40561-022-00212-y}
}

@inproceedings{zhi2021mgsampler,
  author    = {Zhi, Yuan and Tong, Zhan and Wang, Limin and Wu, Gangshan},
  title     = {{MGSampler}: An Explainable Sampling Strategy for Video Action Recognition},
  booktitle = {{Proceedings of the IEEE/CVF International Conference on Computer Vision (ICCV)}},
  year      = {2021},
  pages     = {1513--1522}
}
% DOI not verified.
```

Fixes for existing entries (verified fields only):

```bibtex
% kaur2018: add
  pages = {1--8}, doi = {10.1109/DICTA.2018.8615851}
% vedernikov2024: add
  pages = {4723--4732}
% korbar2019: add
  doi = {10.1109/ICCV.2019.00633}   % pages: not verified
```

## Metadata gaps in the bib

| Key | Missing |
|---|---|
| gupta2016 | Only arXiv ID; no peer-reviewed version found. Add `eprint`/note "Preprint" if you want the label in the reference list. |
| korbar2019 | DOI (10.1109/ICCV.2019.00633, from search listing) and pages (not verified) |
| kaur2018 | Pages and DOI (above) |
| loshchilov2019 | URL (OpenReview) or note; no DOI |
| zhao2025 | Pages and DOI |
| wu2024cmose | DOI. Author list has initials only ("Liu, S.", "Huang, X.", etc.); replace with full names from the CVF page. |
| vedernikov2024 | Pages (above) |
| meng2019 | DOI |
| monkaresi2017 | OK for pages (15--28, as in bib); no DOI field in the bib |
| cheng2024, sityar2026icce, carandang2026tencon | Pages absent; ICCE and TENCON are "accepted" and cannot be verified yet |
| brkic2025, goyal2026, wang2025vlm, vedernikov2025, adams2007, lugaresi2019 | No DOI or eprint field; arXiv ID is only inside the journal field. Consider `eprint`/`archivePrefix` and a "Preprint" note so the apacite output states it. |
| pedregosa2011, paszke2019 | Fine (volume and pages present); no DOI, which is normal for these |

Cited keys missing from the bib: none. Bib entries not cited: none.

## Could not confirm

- **Published versions of Goyal, Wang, Vedernikov, Brkic:** arXiv pages and a few searches show no journal reference. Crossref title queries returned unrelated works (and were rate-limited), so absence is not proven.
- **EngageWild counts:** the thesis table says 195 videos and 78 subjects. A search snippet of the arXiv version of Kaur et al. says "102 videos captured from 75 subjects". I did not open either text, so check the DICTA version before keeping the table row.
- **Springer pages** (bag-of-states volume/issue; ICPR chapter) could not be opened. The ICPR chapter metadata was confirmed through Crossref; the bag-of-states DOI, title and date were seen only in a search listing, and the Crossref query for it was rate-limited.
- **DOIs not independently checked:** Cheng 2024, Sityar 2026 (PERSUASIVE), Zhi 2021, Cai 2023, Wu 2024.
- **Semantic Scholar and dblp** were unavailable (429 and bot block), so no cross-check from those.
- **Venue quality:** I did not assign quartiles. The only venue classification used is journal, conference or workshop as reported on the record.

## URLs read

- arXiv: https://arxiv.org/abs/2606.21861, https://arxiv.org/abs/2506.10334, https://arxiv.org/abs/2511.14749, https://arxiv.org/abs/2302.00431, https://arxiv.org/abs/2509.14769
- Crossref API records: DOIs 10.1109/DICTA.2018.8615851, 10.1007/s11042-023-17534-9, 10.1186/s40561-022-00212-y, 10.1109/ICDMW65004.2024.00069, 10.1007/s10489-022-03200-4, 10.1007/s10489-023-05256-2, 10.1007/s10489-020-02139-8, 10.1109/CRV52889.2021.00028, 10.1109/CVPRW63382.2024.00475, 10.1109/ACCESS.2022.3206779, 10.1007/978-3-031-78201-5_21, 10.1109/CVPR52734.2025.02711
- Semantic Scholar API record for arXiv:2506.10334
- Web search listings (not opened in full) for: Singh 2023 (ICMI), Abedi bag-of-states, Abedi ST-GCN, Zhao ICCV 2025 (CVF), Korbar SCSampler, DAiSEE, MediaPipe workshop version, MGSampler (CVF listing), Vedernikov 2025, Wang 2025, Brkic 2025
- Local: `dlsu-manuscript/myreferences.bib`, `dlsu-manuscript/chapter_1.tex`, `chapter_2.tex`, `chapter_4.tex`, `chapter_5.tex`, `appendix_publications.tex`
