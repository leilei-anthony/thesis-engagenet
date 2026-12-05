# Overnight log: defense revisions (2–3 Dec 2026)

Plan: `C:\Users\PC\.claude\plans\read-the-gs-abstract-meteor-of-0d5b1ee4-75c2-464b-93a6-b8066ac0783d.md`. Nothing here is committed; you review and commit.

## Morning summary (3 Dec)

**What's done.** All 13 panel items are drafted into the manuscript. It builds clean at 126 pages, and the changes since the defense are marked in `main-changes-since-defense.pdf`. Three review rounds ran: fact-check, panel and methods. Their fixes that needed no decision from you are applied. The rest are listed below.

**To read first:**
1. `notes/defense-revisions-summary.md`: the matrix for Doc Jay, with item, what was done, and where. Page numbers are still to be filled in.
2. `main-changes-since-defense.pdf`.
3. `notes/study-guide.md` §14: lessons, check questions, and the design-decision ledger.
4. `notes/reviews/methods-2026-12-02-1.md`: the strongest critique.

**Nothing is committed.** You review and commit.

## Decided 3 Dec and applied
The marked-up changes are in `main-changes-3dec-decisions.pdf`; the study guide has them as D75–D78.
- **B5.** Full outcome grid (Tables 4.4 and 4.5) and the 4-of-6 headline rule.
- **D.** Eye closure at least 0.5 s; threshold-free percentile-rank summary; about 400 frames marked blind to the cue values. No per-participant thresholds.
- **E.** Calendar kept as is (your call: "It'll be fine"). The note to Doc Jay does not raise a schedule risk.
- **Fact-check of the 2 Dec edits** (`notes/reviews/fact-check-2026-12-03.md`): all fixes applied. These were the leftover background-removal text in §1.3, the backbone citations (Savchenko 2021 added to the bib), the 90% interval in §3.8, "versions" wording, the 3,840 runs stated, the LSTM limitation in §1.3 with hedged reasons, the preliminary SMOTE description, and Algorithm 5.1 fitting its page.
- **Also done 3 Dec:** §2.5 learned frame selection; §3.4 Engaged vs. Highly-Engaged; the weights licence (from the README, with no fallback needed); the landmark-check trigger at more than 10% failures (your choice).
- **Still open (F):** nothing in the manuscript. The DAiSEE licence terms arrived on 5 Dec and are in §4.7. MuOE was removed on 4 Dec (your call: the paper can't be accessed). Page numbers in the revision matrix are filled. **Update the ethics Word forms** to mention the cue-marking of about 400 frames (see `notes/ethics-answers.md`).

## Decided 2 Dec (afternoon) and applied
The marked-up changes are in `main-changes-2dec-decisions.pdf`; the study guide has them as D64–D74.
- **A.** Classifiers MLP, SVM and Random Forest, with the LSTM dropped. Backbone EmotiEffNet-B0 on a tight face crop. Weights licence `\pending`.
- **B1–B4, B6.** Participant bootstrap and the clustered McNemar check; 90% equivalence interval; same direction in all five versions; five versions for everything; margin reason from the MLP.
- **C1–C4.** Spaced random selection; the exactly-k check; no background removal, imputation with indicators, and every input standardized; the setup reference and "two feature pipelines".
- **Still open:** B5 (full-grid Table 4.3 and a headline rule), D (cue check), E (schedule and the note to Doc Jay), F (smaller items).

## Open decisions for you (in order of impact; A–C now decided, see above)

**A. Checkpoint** (`notes/checkpoint-classifiers-backbone.md`), which settles 8 of the remaining `\pending` markers:
- **Classifier set.** Claude, the methods reviewer and the panel reviewer all recommend **Set A: SVM, RF and MLP, dropping the LSTM**.
- **Backbone.** Recommended: **EmotiEffNet-B0 on a tight face crop**. Its weights licence and input size still need confirming.

**B. Statistics** (methods review, issues 2–3). These matter for whether a "content > position" claim survives a Q1 review:
- **(B1) Clustering.** Clips are clustered within participants: 26 test participants on EngageNet, 21 on DAiSEE. Use a participant-level bootstrap for the intervals and equivalence, with a clustered McNemar test as a check.
- **(B2)** Use the conventional **90%** interval for the equivalence test. The ±2-point margin stays.
- **(B3) "Reliable"** should require the same direction in all five versions. This was open item M3 since 15 Nov.
- **(B4) Five random states** for the Random Forest and SMOTE (panel D1 and methods review agree).
- **(B5)** Make Table 4.3 a full grid of outcomes, plus a headline rule, for example at least 4 of 6 classifier × arm cells reliable in the same direction and none reversed.
- **(B6)** If the LSTM is dropped, the margin's first reason should use the MLP's seed SD instead of the LSTM's.
- **Power, for context.** The reviewer estimates that the smallest difference the tests can detect is about 2.7–3.8 points on EngageNet. Most preliminary effects were 0.5–1.7 points, so "inconclusive" is a likely outcome. State that in advance.

**C. Fairness of the rule comparison** (methods review issues 1, 4 and 6):
- **(C1)** Random selection has no minimum spacing, while the content and learned rules keep frames at least 7 scanned frames apart. Should random keep the same spacing?
- **(C2)** The content and learned rules can return fewer than k frames. Add a fill rule, or a check on clips where every rule returned exactly k.
- **(C3)** Drop rembg from the MediaPipe arm, impute missing values instead of zero-filling, and standardize every classifier's input. This also removes the CPU bottleneck: rembg on about 1.2–1.8 million frames would take about 7–10 days.
- **(C4)** Call family 9 "two pipelines" rather than "two feature sets", and add a reference classifier that sees only the face's position and size in the image.

**D. Cue check refinements** (methods review issue 7):
- count eye closure only when it lasts at least 0.5 s;
- set thresholds per participant;
- add a percentile-rank summary that needs no threshold;
- validate the cues on about 400 frames during the overlay check.

**E. Schedule.** Show ethics approval, the missing EngageNet training clips, and the DAiSEE licence as gating milestones, with a 1 Feb cut-off. **Flag the late-March risk to Doc Jay.** The reviewer's lowest-value cuts:
- rembg;
- the LSTM;
- mean + self-similarity;
- per-position importance;
- occlusion beyond the best configuration.

**F. Smaller items:**
- the DAiSEE licence terms (§4.7 `\pending`; ethics forms in Appendix A; see `notes/ethics-answers.md` §6);
- MuOE fallback wording if its PDF isn't read by 7 Dec;
- a short §2 paragraph on learned frame selection (R3);
- a §3.4 note on what separates Engaged from Highly-Engaged;
- an action threshold for the landmark check.

**Show Doc Jay:** the changed general objective and specific objectives 1, 2 and 4, and the scope growth (DAiSEE, learned features, learned selector).

## Open decisions for you (original list)
- ~~DAiSEE location~~: done, 2 Dec.
- Classifier set and backbone: see A above.
- MuOE PDF: not yet available.

## Task log
| Time | Task | Status | Output |
|---|---|---|---|
| 2 Dec | Agent definitions in `.claude/agents/` (lit-researcher, fact-checker, methods-reviewer, panel-reviewer) | done | `.claude/agents/*.md` |
| 2 Dec | `.gitignore`: `dlsu-manuscript/references/` | done | publishers' PDFs stay local |
| 2 Dec | Snapshot of the defended version | done | `versions/2026-11-30-defended/` |
| 2 Dec | Research round 1 (5 researchers, in the background) | B, C1, C2, D done; A running | `notes/research/{b,c1,c2,d}-*.md` |
| 2 Dec | Panel PDFs: the Read tool refused them as "password-protected". They are owner-restricted only (no open password), so their text was extracted to the scratchpad (not the repo) and read | done | `scratchpad/papers-text/` |
| 2 Dec | Item 9: GO now includes Obj 3. Obj 1 names DAiSEE and learned features; Obj 2 adds learned selection; RQ2 now covers features and dataset (§1.1, §4.1) | drafted | `chapter_1.tex`, `chapter_4.tex` |
| 2 Dec | Item 7: binary task tied to its future use ("not fully attentive", after-lesson, group-level); §1.4 use sentence; 12.3–20.3% from Table 5.3 | drafted | `chapter_1.tex` |
| 2 Dec | Item 1: §1.1 gap paragraphs; §2.6 text and three Table 2.4 rows (Zhou, MuOE, Almotairi); §2.8 synthesis, Table 2.5 rows and gap sentence. MuOE details are `\pending` until the full text arrives | drafted | `chapter_1.tex`, `chapter_2.tex`, `myreferences.bib` |
| 2 Dec | Items 12, 4 and 13 (part): §4.3 rewritten. Two feature arms; what happens when a participant looks away (Kartynnik 2019; model card; Hammadi 2022); landmark quality with the published error and a 100-frame spot check per split; face-loss measures. Backbone is `\pending` | drafted | `chapter_4.tex` |
| 2 Dec | Item 12: §4.4 gap-aware runs for velocity and BOCPD, with the note that ICCE frames are not reproduced on clips with gaps | drafted | `chapter_4.tex` |
| 2 Dec | Research A (classifiers, backbones) done → checkpoint memo | done | `notes/checkpoint-classifiers-backbone.md` |
| 2 Dec | Item 3: §3.3 eye closure + "are such signals still informative?" (Abedi 2024; TCCT-Net); §3.4 rewritten as the user's three reasons (brief cues with miss probabilities; lasting shifts; the rules don't know what a cue is); §3.9 H1–H4 | drafted | `chapter_3.tex` |
| 2 Dec | §4.6: nine families (counts `\pending`); five versions for learned selection; new §4.6.7–4.6.10 (generalization rule, cue coincidence, face-loss reference, what classifiers use); replicability rule moved to 16 conditions (≥ 9, α `\pending`); Table 4.3 learned rows | drafted | `chapter_4.tex` |
| 2 Dec | Item 6: §2.2 second-dataset paragraph (CMOSE, RAER, EngageWild, CASED reasons); CASED row in Table 2.1; §4.2 DAiSEE subsection (split details `\pending`); §4.1 design; pipeline figure; §4.7 DAiSEE and overlays | drafted | `chapter_2.tex`, `chapter_4.tex` |
| 2 Dec | §1.3 Data, Data preparation (two arms), Task (deep network via the learned arm), Evaluation (descriptive analyses; generalization); §1.4 | drafted | `chapter_1.tex` |
| 2 Dec | Ch. 5: remaining steps, Algorithms 5.1 (gap-aware, learned branch) and 5.2 (datasets, arms), calendar rows | drafted | `chapter_5.tex` |
| 2 Dec | Abstract (249 words) | drafted | `abstract_en.tex` |
| 2 Dec | Bib: 13 new verified entries; metadata fixes (Kaur, Korbar, Vedernikov); Brkic labeled as a preprint in §2.5 | done | `myreferences.bib` |
| 2 Dec | Build clean: 125 pages; one 2 pt overfull line; 16 `\pending` markers | ok | `main.pdf` |
| 2 Dec | Notes: study guide §0 D53–D64 and §14 (lessons, check questions, design-decision ledger, must-reads); revision matrix; ethics-answers §6 (DAiSEE) | drafted | `notes/study-guide.md`, `notes/defense-revisions-summary.md`, `notes/ethics-answers.md` |
| 2 Dec | Review round 1: fact-check. All numbers verified. 25 fixes applied: five→six datasets; "reducing" false positives; Almotairi "reports no comparison that isolates"; MuOE claims `\pending`; Abe wording; rule count; family 9 once per dataset; Ch. 3 framework figure; stale "four classifiers"; H3 scope; H1 trend descriptive; α example; "selfies"; positional off-by-one; conference-paper caveat. Verification record for CMOSE/CASED/EngageWild written | done | `notes/reviews/fact-check-2026-12-02-1.md`, `notes/research/e-dataset-candidates.md` |
| 2 Dec | Methods and panel reviewers (Opus) stopped at the 5-hour usage limit and saved nothing. The user moved both to Sonnet, and both were rerun as named agents | rerunning | `.claude/agents/*.md` |
| 2 Dec | `CLAUDE.md` created: never read `chapter_2.tex` whole | done | `CLAUDE.md` |
| 2 Dec | DAiSEE counted from its label files (no video opened). Subject-independent split, 70/22/21 participants; 5,358/1,429/1,784 labeled clips; t=3 negatives 53.5/68.5/54.4%. `TestLabels.csv` repeats the validation clips. Results in Table `tab:daisee`, §1.3, §4.2 and §5.2.3 | done | `notes/research/f-daisee-counts.md` |
| 2 Dec | Review round 1, panel review (Sonnet). 6 of 13 items addressed, 7 partly, none missing. Fixed:<br>• 19 overclaims (Whitehill; "mostly" fixed preprocessing; Abedi sampling-rate exception; selector input includes pose; "more useful to these classifiers"; "indicates"; "fixed in this proposal"; Abedi CAMs "in example frames"; BOCPD "onsets of up to k"; H1 mechanism per rule; H2 "head and body movements"; H3 "this selector", within the margin; the face-loss trace; "arguably")<br>• R1: DAiSEE in the operational definition; the level-3 correspondence stated as an assumption; the generalization paragraph rewritten<br>• AI-sounding templates ("responds in three ways", the question heading, "deliberately keeps narrow", the cleft sentence)<br>• reasons added for the scan rate and resize, the shoulder check, positional spacing in valid frames, smoothing and separation, BOCPD (synthetic check only), SMOTE (continuity), Holm per family, cue thresholds, and DAiSEE's validation class mix | done | `notes/reviews/panel-2026-12-02-1.md` |
| 2 Dec | **For you (panel review):**<br>(D1) run the Random Forest and SMOTE with 5 random states (`\pending` added in §4.5)?<br>(D3) standardize the neural networks' inputs too? They are currently unstandardized, which is inconsistent<br>(D12) re-check the ±2-point margin for DAiSEE and the learned arm<br>(D4/D5) the reason for background removal in the MediaPipe arm, and zero-filling<br>a short §2 paragraph on learned frame selection (SMART, Ilse), for R3<br>a §3.4 note on what separates Engaged from Highly-Engaged<br>an action threshold for the landmark check | open | — |
| 3 Dec | Review round 1, methods review (Sonnet). Corrections applied:<br>• the learned selector stops early on held-out training participants, not the validation split (leakage)<br>• validation and test frames come from averaging the five fold selectors<br>• the paired tests compare accuracy, while macro F1 is used for reporting and selection<br>• "not replicated" replaces "specific to that dataset"<br>Its design and statistics recommendations are listed for you in the summary (B–E) | done / open | `notes/reviews/methods-2026-12-02-1.md` |
| 3 Dec | Diff PDF built with latexpand and latexdiff (tables, figures and algorithms shown in their new form, unmarked) | done | `main-changes-since-defense.pdf` |
| 2 Dec | Not changed, with reason: Brkic is labeled a preprint only where it is described (§2.5). The reference list marks it "arXiv preprint" everywhere else | logged | — |
| 3 Dec | B5 and D applied (Tables 4.4–4.5, headline rule, cue refinements); fact-check of the 2 Dec edits run and all 9 fixes applied; Savchenko 2021 added to the bib. Build clean: 133 pp., one 2 pt overfull | done | `main-changes-3dec-decisions.pdf`; `notes/reviews/fact-check-2026-12-03.md` |
| 3 Dec | Small items: §2.5 learned selection, §3.4 class boundary, weights licence (\pending removed), landmark-check trigger. Build clean, 133 pp. Remaining `\pending`: MuOE (×6 incl. Table 2.4 cell), DAiSEE licence | done | `main-changes-3dec-decisions.pdf` (rebuilt) |
| 3 Dec | Lean-down (plan approved): 28,713 → 23,738 words, 133 → 124 pp., build fully clean (old §1.3 overfull also gone). No citation lost, `\pending` markers unchanged, abstract 249. Fact-check of the lean run | done | `main-changes-leandown.pdf`; `main-changes-since-submitted.pdf`; `notes/reviews/fact-check-2026-12-03-lean.md` |
| 4 Dec | Sources: dropped bosch2016 and monkaresi2017 (§2.1, background only); 81 cited. Preprint check (`notes/research/h-preprint-status.md`): none of brkic2025, goyal2026, vedernikov2025 or wang2025vlm has a peer-reviewed version yet, and all quoted numbers match. brkic2025 wording softened in §2.5, §2.8 and §3.4 to "differed between datasets and between models" / "no single rule is best everywhere". 123 pp. | done | diffs rebuilt |
| 4 Dec (pm) | Your Ch. 1 comments: §4.2 subsections now "EngageNet" and "DAiSEE"; "markedly" → "greatly" (§1.1) and "much" (§4.3); MuOE removed (6 `\pending` gone, Table 2.4 row, "three" → "two" studies in §2.6, §1.4 sentence); Filipino abstract added (`abstract_fil.tex`); why face-lost frames are never selected (§1.3, §4.3); why blendshapes rather than action units (§1.3, §3.3). Build clean, 124 pp. Only `\pending` left: DAiSEE licence | done | `main-changes-4dec-comments.pdf`; `main-changes-since-submitted.pdf` rebuilt |
| 5 Dec | Small CNN check (your call, after asking for a CNN classifier): new §4.6.10 "Convolutional Network Check" (Zhou-style CNN on 48×48 grayscale face crops, 160 networks, families 1–6 and 8 repeated, 86 comparisons outside the 1,188 and the 4-of-6 rule). Pointers in §1.3 and §4.5, ethics storage clause (§4.7), Ch. 5 steps and Algorithm 5.2, matrix row 5, Doc Jay note bullet. "What the Classifiers Use" is now §4.6.11. Abstracts unchanged. Build clean, 125 pp. | done | `main-changes-5dec.pdf`, `main-changes-since-submitted.pdf` rebuilt, matrix pages refilled |
| 5 Dec (pm) | DAiSEE licence terms (from you) written into §4.7: research use only, no images to second parties, images only of listed subjects with a copyright notice (none shown), and two papers to cite. Kamath et al. (2016, WACV) added to the references (Crossref-checked). Last `\pending` removed. Matrix header and row 6, ethics answers §6, study guide D88 updated. Build clean, 125 pp. | done | `main-changes-5dec.pdf` (both 5 Dec changes), `main-changes-since-submitted.pdf` rebuilt |
| 5 Dec (pm) | §4.6.11 face regions: "the shoulders" removed, because the tight face crop of the learned arm contains none (and "and keypoints" with it). | done | `main-changes-5dec.pdf`, `main-changes-since-submitted.pdf` rebuilt |
| 5 Dec (pm) | Pre-send review, your calls: semicolons removed from running text only (10, all in Ch. 4; lists, tables, figures and algorithms keep theirs). Ch. 3 no longer assumes one dataset (§3.1 Affect and Emotion). Calendar: proposal defense moved to Completed. Fig. 4.1: 1,520 values. Cross-references to the cue check and the equivalence margin made exact (Ch. 3, §5.2.3). §3.9 text and caption name the feature arm. §4.7: EngageNet named as the dataset processed before review, and "DAiSEE has not yet been processed for this study". Ethics forms set aside for now (your call). Build clean, 125 pp. | done | `main-changes-5dec.pdf`, `main-changes-since-submitted.pdf` rebuilt |
| 2 Dec (pm) | Your decisions A, B1–B4 and C1–C4 applied in 65 edits across the abstract and Ch. 1–5, with 5 new verified bib entries (Savchenko 2022, CLIP4Clip, Field & Welsh, Durkalski, Josse). Build clean: 130 pp., one 2 pt overfull | done | `main-changes-2dec-decisions.pdf`; `notes/research/g-decision-sources.md` |
| 2 Dec | Item 2: §1.3 frame-selection paragraph (why fixed rules are central; learned selector as a reference; 16 conditions); §4.4 learned selector (attention MIL, cross-fitting by participant, 5 versions); Table 4.1 row | drafted | `chapter_1.tex`, `chapter_4.tex` |
