# Fact-check of the 2 Dec 2026 decision edits (2026-12-03)

Reviewed: frozen post-decisions copy (`...\scratchpad\post-decisions\`), diffed against pre-decisions. All line numbers refer to the post-decisions files. Build was done in a scratch copy (live tree overlaid with the post-decisions .tex/.bib), with pdflatex, bibtex, then two more pdflatex runs.

## 1. Blocking issues

**B1. Leftover background removal in Ch. 1.**
- `chapter_1.tex:96`: "the second extraction pass, which removes the background and locates facial landmarks, is run once for each selected frame".
- This contradicts the no-rembg decision, `chapter_4.tex:164` ("Neither arm removes the background") and `chapter_4.tex:168` ("Fourth, the background ... will no longer be removed").
- Fix: "the second extraction pass, which locates facial landmarks or computes the learned features, is run once for each selected frame".

**B2. Overstated source support: EmotiEffNet-B0 and engagement (savchenko2022).**
- `chapter_1.tex:64`: "The network is EmotiEffNet-B0, ... whose features have been used to classify engagement in online learning \cite{savchenko2022}".
- `chapter_4.tex:164`: "Features from it have been used to classify engagement in online learning \cite{savchenko2022}".
- `notes/research/g-decision-sources.md` §3 and §5 say only the abstract page was seen. The abstract supports a single network, pretrained on face identification and fine-tuned on AffectNet, used for emotion and engagement in online learning. It does not state B0, the pooling, or the classifier.
- Supported: the family of network, the pretraining, and the engagement use. Not checkable: that the paper's network is the B0 variant used here.
- Fix: write "a network of the EmotiEffNet family, whose features Savchenko et al. used to classify engagement in online learning". Or confirm B0 from the full text before the claim stays.

## 2. Policy and source issues

- `myreferences.bib` (new entries). All five exist, and the metadata matches the Crossref-verified records in `g-decision-sources.md` and `a-classifiers-backbones.md`. I found no authors, volume, pages or DOI errors.
  - savchenko2022: IEEE TAC 13(4):2132-2143, 2022. This is 2021+ journal and OK.
  - luo2022clip4clip: Neurocomputing 508:293-304, 2022. This is 2021+ journal and OK. Its record is in `a-classifiers-backbones.md` (line 52; quote at line 113).
  - josse2024: Statistical Papers 65(9):5447-5479. This is 2021+ journal and OK.
  - field2007 (JRSS-B 2007) and durkalski2003 (Stat. Med. 2003): pre-2021, both method origins. This is allowed by policy.
- **P1 (weak verification).** field2007 was verified by Crossref metadata only; the note says "Do not attribute a specific result to it beyond its title". Its uses:
  - `chapter_3.tex:186`: "whole clusters are resampled \cite{field2007}". Consistent with the title and the method; low risk.
  - `chapter_3.tex:186`, "Resampling the clips one by one would treat them as independent and make the interval too narrow", and `chapter_4.tex:270`, "resampling them one by one would make the intervals too narrow". These are not sourced to any text read. Reasonable statistical reasoning, but not checkable. Fix: keep the sentence uncited, or soften to "would tend to make the interval too narrow". No change needed otherwise.
- **P2 (weak verification).** durkalski2003 was verified from the abstract only. `chapter_3.tex:182` and `chapter_4.tex:270` say it is an adjustment of McNemar for clustered data, which is what the abstract says. Supported.
- josse2024. `chapter_4.tex:166`: "Filling in the mean before training is consistent for prediction when whether a value is missing carries no information". This matches the Josse abstract quote in the note. Supported. The manuscript correctly does not claim that Josse endorses mean imputation plus indicators.
- lakens2017 (90% CI = two one-sided 5% tests): `chapter_3.tex:188` and `chapter_4.tex:295` match the quoted footnote 2. Supported.
- luo2022clip4clip and abedi2024bag. `chapter_2.tex:207` and `chapter_4.tex:228`, "Models that ignore order have also matched or outperformed sequence models on small datasets", match the notes. CLIP4Clip's mean pooling was best on small datasets; Bag of States beat the TCN. Supported.
- `chapter_4.tex:226`, "No peer-reviewed study found in this review applies them to three to seven frames", matches `a-classifiers-backbones.md` item 1. Supported.
- The sources cited for the classifier set (zhou2022keyframes, almotairi2026mff, abedi2024bag) are described as in the notes: about 3 frames with a linear SVM, 8 frames with an MLP, and whole-video summaries with SVM and RF.

## 3. Consistency issues

**C1. Interval level, Ch. 3 versus Ch. 4.**
- `chapter_3.tex:186`: "In this study, the quantity is the difference in accuracy ... and its interval is what the equivalence test below relies on", right after describing a 95% interval.
- The equivalence test now uses a 90% interval (`chapter_3.tex:188`; `chapter_4.tex:295`).
- Fix: in `chapter_3.tex:186`, end with "...its 95% interval is reported with each comparison, and a 90% interval is used for the equivalence test below".

**C2. Terminology: "seeds or draws" versus "versions".**
- `chapter_4.tex:348`: "averaged over seeds or draws where these apply".
- `chapter_1.tex:94`: "paired tests repeated over seeds and draws".
- `abstract_en.tex:9`: "repeated over five seeds".
- Elsewhere the decision is "five versions" (`chapter_1.tex:74`; `chapter_4.tex:236`, `:291`).
- Fix:
  - `chapter_4.tex:348`: "averaged over the five versions".
  - `chapter_1.tex:94`: "repeated over five versions".
  - Abstract: "repeated over five versions of every configuration".

**C3. The 3,840 training runs are not stated anywhere.**
- Grep for "3,840", "training runs" and "twelve" finds nothing in the abstract, Ch. 1, Ch. 4 or Ch. 5.
- The decision count is 16 conditions × 12 configurations (3 classifiers × 4 combinations) × 5 versions × 2 datasets × 2 arms = 3,840 (arithmetic checked).
- Fix: add a sentence in `chapter_4.tex` §4.5 (near `:236`) and in the Ch. 5 Training step (`chapter_5.tex:121`): "In all, 3,840 models are trained (16 conditions, 12 configurations, 5 versions, 2 datasets, 2 arms)".
- If the omission is deliberate, ignore this.

**C4. The LSTM-as-limitation is stated only in Ch. 4.**
- `chapter_4.tex:228`: "dropping the LSTM is a limitation of the design". This is good.
- Ch. 1 §1.3 (`chapter_1.tex:64`, `:70`) gives the reason but never calls it a limitation. The limitations are scattered; there is no explicit list.
- Fix: add one sentence to `chapter_1.tex:70`: "Not using a sequence model is a limitation: the study cannot say whether one would do better than the temporal representations".

**C5. The reason for dropping the LSTM is asserted as fact in three places, but Ch. 4 admits it is untested.**
- `chapter_1.tex:64`: "because three to seven frames leave little order for them to learn".
- `chapter_3.tex:147`: "With three to seven frames there is little order for a model to learn".
- `chapter_5.tex:99`: "because it did not differ from the MLP and three to seven frames leave little order for it to learn".
- `chapter_4.tex:228` says "there is little order ..." and, in the same paragraph, "no study has compared a sequence model with these representations at three to seven frames".
- The preliminary result (LSTM not different from MLP, `docs/methodology-and-results.md:182`) supports the rationale, but it is an argument, not a finding.
- Fix: use "may leave little order for them to learn" or "leave little order, so ... is expected to".

**C6. SMOTE history.**
- `chapter_4.tex:247`: "In the preliminary study, SMOTE was applied to the MLP's frames before they were combined."
- `src/train.py:37-63` flattens the padded sequences to (max_seq_len × feature_dim) vectors and applies SMOTE to those. It applies to the LSTM and MLP datasets, with random_state=42. I could not confirm "the MLP's frames before they were combined".
- The same paragraph says "SMOTE had no material effect, because the training data were already nearly balanced" and, in the next sentences, "applied here so that every condition is trained on exactly balanced data" and "kept ... for continuity and is not expected to raise accuracy". These are slightly redundant and slightly in tension. The rationale is fine, but "for continuity" and "exactly balanced" are two different reasons.
- Fix: "In the preliminary study, SMOTE was applied to the flattened frame sequences of the neural networks". Merge the reasons into one sentence.

**C7. Primary tests versus clustering.** This is a note only. The primary p-values are the exact McNemar test on clips (`chapter_4.tex:270`), and the cluster-aware tests are only a check. The CIs and the equivalence test are participant-level. This matches the stated decisions. The manuscript does say so (`:270`: "The McNemar test also treats clips as independent. As a check ..."). I flag it for the reader only.

## 4. LaTeX issues

- No undefined references, citations, or labels (all `\ref`/`\cite` keys resolve). The BibTeX warning is only "`others' not consistent with 6th ed. of the APA Manual".
- Brace balance is zero in all six edited files.
- **L1.** `chapter_5.tex:174` (Algorithm 5.1, "Frame selection"): "LaTeX Warning: Float too large for page by 26.32155pt". The random branch now has extra lines (spacing and the fill step). Fix: split the algorithm into two parts, or add `\small` or `\footnotesize` inside the algorithm, or give it `[p]` placement.
- Only one overfull box, 2.3pt in a paragraph at lines 66-67 of an included file. None over 10pt.
- After three passes, one "Label(s) may have changed" warning remained. One more run settles it.
- `\pending` markers remaining: exactly as expected.
  - MuOE ×5: `chapter_1.tex:27`, `:29`, `:68`; `chapter_2.tex:191`, `:219`.
  - EmotiEffNet weights licence: `chapter_4.tex:164`.
  - DAiSEE licence: `chapter_4.tex:396`.
  - No `\pending` for the classifier set or the backbone remains.

## 5. Leftover scan results

- LSTM as a classifier of the proposed study: none. Remaining mentions are the preliminary study (Ch. 5 tables and prose), related work (`chapter_2.tex:88`, `:91`, `:207`), and the explicit "not used" statements.
- rembg or background removal: only B1.
- "four classifiers": only preliminary-study contexts (`chapter_5.tex:56`, `:58`, `:76`; abstract and `chapter_1.tex:27`, "All four classifiers tested"). All fine.
- Zero-filling: none. "Zero is not used for filling" at `chapter_4.tex:166` is correct. The zeros in Concatenation and in similarities for missing frames (`chapter_4.tex:241` and `:243`) are padding for absent frames, not value fill.
- 254 tests and 590 runs: not present in the post-decisions chapters.
- Stale text: `chapter_4.tex:348` and `chapter_1.tex:94`, see C2.

## 6. Checked and OK

- Classifier set. MLP (64/32, untuned) at `chapter_4.tex:231`. SVM-RBF with defaults (C=1, gamma "scale") at `:232`. Random Forest with 100 trees at `:233`. These agree across the abstract (`:9`), `chapter_1.tex:70`, `chapter_3.tex:157-165`, `chapter_3.tex:215` (TikZ), `chapter_4.tex:29`, `:60-62` (Fig. 4.1), `:226`, `:238`, and `chapter_5.tex:99`, `:121`.
- Learned arm. EmotiEffNet-B0, frozen, tight crop with no margin, 224×224, 1,280 values at `chapter_4.tex:164`. 1,280 appears again at `:238`. The 224 size, the no-margin crop and the 1,280 width are supported by `g-decision-sources.md`.
- MediaPipe arm. 52 + 1,434 + 32 = 1,518; plus 2 indicators gives 1,520 (`chapter_4.tex:166`, `:238`, `chapter_1.tex:64`). Training-mean fill, standardization of all classifier inputs, and SMOTE on the combined vectors for all three classifiers agree across Ch. 1, Ch. 4 (`:236`, `:247`) and Alg. 5.2 (`chapter_5.tex:190-192`).
- Random selection. Spacing of at least 7 scanned frames; nested across k; fill without spacing when short. Seeds 42 to 46. Consistent across `chapter_4.tex:41` (Table 4.1), `:186`, `chapter_5.tex:117` and Alg. 5.1 (`:146-150`). Nesting also holds when the fill step is used. The "about 86%" figure at `chapter_4.tex:186` recomputes to 86.0% (n = 150, k = 7, gap ≥ 7).
- Versions. Version i uses seed 41+i and draw or selector i (`chapter_4.tex:236`, `:291`, Alg. 5.2). "Reliable" means significant in all five versions with the same direction (`:291`), and equivalence in all five (`:295`).
- Conditions. 5 rules × 3 k + SME at k = 3 = 16 (`chapter_1.tex:66`; `chapter_4.tex:29`, Table 4.1; `chapter_5.tex:118`).
- Comparison families (recomputed). Per dataset and arm: 18/18/9/9/45/3/144/27 = 273 (`chapter_4.tex:272`, check: 2×3×3, 2×3×3, 3×3, 3×3, 5×3×3, 3, 16×3×3, 3×3×3). Family 9 is 16 × 3 = 48 per dataset. Total = 273 × 4 + 48 × 2 = 1,188 (`chapter_4.tex:272`, `chapter_5.tex:122`). The family list at `chapter_4.tex:274-283` agrees.
- Exactly-k check: families 1-4 and 8 on the clips where every rule, in every version, kept min(k, n) (`chapter_4.tex:286-287`; `chapter_5.tex:122`, Alg. 5.2 line `:194`).
- Statistics. Participant-level paired bootstrap, 10,000 resamples (`chapter_4.tex:270`); clustered McNemar check (`:270`); 90% equivalence intervals with ±2-point margin (`:295`); Holm within families (`:272`). Participant counts 26 (EngageNet test) and 21 (DAiSEE test) agree with `chapter_1.tex:56`. Margin arithmetic (2% of 2,000 to 2,250 = 40 to 45; 2% of 1,784 = 36) is right. Test sizes 2,005 and 2,227 match `docs/methodology-and-results.md:45`, `:103`.
- Replicability. 3 representations × 3 classifiers = 9 counts, alpha = 0.05/9 ≈ 0.0056 (`chapter_4.tex:312`). Criterion of at least nine of sixteen conditions (`:314`). Both are correct.
- Reference classifiers. Two class-weighted logistic regressions with AUC, on the common set and on all clips (`chapter_4.tex:371-375`; `chapter_5.tex:122`; `chapter_1.tex:77`). The setup reference and the face-loss reference are named consistently.
- Preliminary-study numbers: SVM 0.70 macro F1, Random Forest +4.79 points, LSTM and MLP indistinguishable (`docs/methodology-and-results.md:22`, `:142`, `:182`). The abstract and Ch. 5 match.
- Ch. 3 McNemar example (60 of 100 giving p ≈ 0.057, two-sided) recomputes correctly.
- Bib keys. Every `\cite` key in the edited files resolves in the build.

## 7. Notes (not for change)

- The decision to drop the LSTM leaves "classifier" differences confounded with the kind of model only through the three kept classifiers. The manuscript handles this by naming it a limitation (`chapter_4.tex:228`). It is consistent with the settled decision.
- The 90% interval and the "all five versions" rule for equivalence are stricter than a single test. Many comparisons will end inconclusive. The manuscript already says so (`chapter_4.tex:297`).
