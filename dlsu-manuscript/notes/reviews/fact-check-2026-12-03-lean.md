# Fact-check of the 3 Dec 2026 lean-down edit

Compared: `pre-lean/` against `post-lean/` in the session scratchpad (sentence-level diff of chapters 1 to 5; abstract and appendices are byte-identical).
All line numbers are in the post-lean copy. Ch. = chapter. The build log is in section (f).

No blocking errors found. No defining number, `\pending{}` marker, table row, hypothesis, objective or research question was lost or changed. There are 2 medium and 6 low issues, each with a suggested fix.

---

## Ranked issues

### MEDIUM

**M1. (d) "Outperformed" claims lost their qualifier.**
- `chapter_3.tex:87`: "A graph network on MediaPipe landmarks outperformed a Transformer on OpenFace features \cite{abedi2024stgcn}".
- `chapter_2.tex:102`: "... and reached 71.2% on the validation split, against 69.1% for the Transformer baseline".
- Problem: the old Ch. 2 text said "With an ordinal training scheme, it reached 71.2%". The research note (`research/b-cues-landmarks.md` item 4) gives 69.37 for the non-ordinal version against 69.10 for the Transformer, so the plain "outperformed" is overstated. In Ch. 3 the figures were also removed, so the claim can no longer be checked there.
- Fix in Ch. 2: "... over every frame with a spatial-temporal graph network and, with an ordinal training scheme, reached 71.2% on the validation split, against 69.1% ...".
- Fix in Ch. 3: "A graph network on MediaPipe landmarks, trained with an ordinal loss, reached a higher validation accuracy (71.2%) than a Transformer on OpenFace features (69.1%) \cite{abedi2024stgcn}, and TCCT-Net, using two head-pose signals, reached a higher validation accuracy (68.9%) than image-based networks (54.7 to 58.9%) \cite{vedernikov2024}."
- The TCCT-Net clause and the Ch. 2 figures 68.9 and 54.7 to 58.9 (50 or 60 frames; validation split) match the note. The class activation map sentence is fine.
  - It now sits at Ch. 2 L102 after the Abedi sentence.
  - "its" reads correctly as the graph network.
  - The wording matches the note (iris, eye, jawline; looking away, phone, nearly closed eyes).

**M2. (a) The reason for the clip-loss report is gone.**
- `chapter_4.tex:140` (common set).
- Old (Ch. 4 L160): "The number of clips lost in this way is reported by engagement level."
- Post: only "so that the common set and every exclusion from it can be reported". The BOCPD paragraph (L210) says clips lost are "counted and reported", with no breakdown by level.
- Why it matters: exclusion may fall unevenly on Not-Engaged clips, because they have the most face loss.
- Fix: in L140, "... every exclusion from it can be reported, by engagement level."

### LOW

**L1. (a) The α = 0.05/9 reason was cut.**
- `chapter_4.tex:316`.
- Old: "... and the chance that any of them is too high is at most 5%."
- Post: "so $\alpha = 0.05/9 \approx 0.0056$" with no stated reason.
- Fix: "... so $\alpha = 0.05/9 \approx 0.0056$, which keeps the chance that any of the nine counts is too high at or below 5%."

**L2. (a) Two small reasons or conditions were dropped.**
- `chapter_4.tex:166`.
  - Old: "In the learned arm, no values are missing, because every selected frame has a face found in the first pass."
  - Post: "In the learned arm, no values are missing."
  - Fix: restore "because every selected frame has a face found in the first pass".
- `chapter_4.tex:164`.
  - Old: "This study uses the network for academic research only."
  - It is the compliance half of the Apache-2.0 sentence.
  - Fix: append "; this study uses it for academic research only" to the sentence ending "...commercial use.\footnote{...}".

**L3. (b) Seeds "42 to 46" are no longer explicit anywhere.**
- Ch. 4 L184 (random), the learned-selector paragraph (L214) and Ch. 5 L117 all lost it.
- Only "version $i$ uses seed $41+i$" (L234) remains. Nothing there says $i = 1,\dots,5$.
- Fix at L234: "Version $i$ ($i = 1, \dots, 5$) uses the random seed $41 + i$, that is, 42 to 46, for ...".

**L4. (b) Preliminary-study balance counts are gone.**
- Old (Ch. 4 L135): "the training data used was close to balanced under it (1,375 negative and 1,344 positive clips)". These counts now appear nowhere.
- The DAiSEE and EngageNet counts are still in Tables 4.2, 4.3 and 5.3. The positive count 3,740 survives only as 7,879 − 4,139 (derivable).
- Fix: add to Ch. 5 §prelim, after the common-set table caption, "(training data: 1,375 negative and 1,344 positive clips)".
- The old Ch. 1 and Ch. 4 mentions of 70/22/21 DAiSEE participants are now only in Table 4.3, which is fine.

**L5. (c) Two pointers are now coarse or hollow.**
- `chapter_1.tex:64`: "whether the findings hold with action units is not tested (Section~\ref{sec:indicators})".
  - Ch. 3 L79 (§3.2) lost its sentence "Blendshapes have not been shown to describe engagement-related facial movement better than action units, and the study does not test ...".
  - The section now holds only the reason "for continuity with the preliminary study".
  - Fix: either drop the pointer in Ch. 1, or restore the single Ch. 3 sentence.
- `chapter_4.tex:193`: "(Section~\ref{sec:evaluation})" for "a clip can contribute fewer than $k$ frames".
  - The report of this lives in §4.6.1 Metrics (L262).
  - Old pointer was `sec:metrics`.
  - Fix: change to `sec:metrics`.

**L6. (d/f) Wording nits introduced by merging.**
- `chapter_2.tex:207`: comma splice. "model the sequence of segments with a Transformer or an LSTM, \citeA{abedi2021} modeled ...". Fix: replace the first comma with a semicolon.
- Ch. 2 L207 also dropped "so order is kept across segments but not within them". It is a one-clause gloss that supports the later argument about order, so restore it if space allows.
- `chapter_4.tex:110`: "(Section~\ref{sec:generalization}); Section~\ref{sec:rw-datasets} explains ..." has a capital after a semicolon. Fix: use a period.
- `chapter_4.tex:135`: colon, then a capital "Highly-Engaged". Fix: use a period, or "Highly-Engaged" stays with a comma.
- `chapter_3.tex:141`: the cosine example says similarities "of 0, 1, and 0" without naming the pairs.
  - The old text said first-second, first-third, second-third.
  - Fix: "...have cosine similarities of 0 (first and second), 1 (first and third), and 0 (second and third)".

**L7. (d) Minor overstatement, kept for completeness.**
- `chapter_1.tex:96`: the old significance sentence "the number of frames kept also determines the cost of feature extraction" was removed.
- The idea survives in Ch. 1 L68 ("only the chosen frames need the costly second extraction pass") and Ch. 4 L262.
- No action needed unless you want the practical-implication sentence back in §1.5.

---

## (a) Design decisions: reason kept or lost

Every design decision I checked kept a stated reason where it is introduced. The exceptions are in M2, L1 and L2.

Reasons checked and still present (post-lean line):
- Ch. 4 §4.1 blanket sentence (L29) plus the "No hyperparameter search ... so that differences reflect selection rather than tuning" reason (L247).
- Not-Engaged, three reasons (Ch. 1 L70).
- VLMs, three reasons (Ch. 1 L72). The hosted-model and EngageNet agreement reason is in Ch. 1, so Ch. 2's pointer to §1.3 is valid.
- MediaPipe arm and learned arm: the same-selected-frames reason, the "two pipelines, not landmarks alone" caveat, and the "one arm at a time" reason (Ch. 4 L150).
- EmotiEffNet-B0, three reasons (L164), and weights fixed (L164).
- Validity checks, with the reason and the "may themselves show a cue" caveat (L152).
- Gap handling (L160, L193).
- Landmark check: the 10% rule and "cannot be tuned to the results" (L162).
- Positional counted in valid frames (L182).
- Random: the minimum-separation fairness reason, with the 86% figure verified at about 85 to 86% (L184).
- Smoothing, window and separation kept from the preliminary study (L193).
- BOCPD: two-direction averaging reason (L208), the 50-frame memory, the synthetic-only check (L210).
- Learned selector: cross-fitting leakage reason and the early-stopping reason (L212 to L214).
- Three classifiers as three kinds of learner (L224). Ch. 3's "three classifiers" sentence was deleted, but this one stays.
- Sequence models dropped, with the limitation stated (L226).
- Standardization reason: reworded, intended (L234).
- SMOTE (L243 to L246); five seeds.
- "Reliable only if significant in all five versions" with its preliminary-study reason (L289).
- Participant-level bootstrap reason (L268).
- Clustered McNemar check reason (L268).
- Families "answering one question" and Holm "within family" (L270).
- 4-of-6 rule: smallest majority, and both arms needed (L303).
- 2-point margin: three reasons (L296). The 90% interval reason (two one-sided tests) is in Ch. 3 L182, and Ch. 4 points to §3.8.
- Best configuration on validation (L369).
- Two-dataset rule (L374).
- Cue thresholds: 5th and 95th percentile, half-second rule, and the 400-frame check (L387 to L391).
- Face-loss reference (L400).

## (b) Numbers and facts that vanished or changed

No design-defining number is lost or changed.
- Present and unchanged in count or value: k = 3/5/7; 41+i; 1,518/1,520/1,280; 1/20 hazard; L = 7; 50-frame cap; prior (0, 1, 2, 1); 5-frame smoothing; 7-frame separation; 16 conditions; 3,840; 1,188; family sizes 18/18/9/9/45/3/144/27 and 48; 273; α = 0.05/9; 10,000 resamples; 90 and 95% intervals; ±2; 4-of-6; 26 and 21 test participants (now in L268); 10 of 100 frames. The 25 selectors per dataset appears once (L214).
- Seven `\pending{}` markers in both copies: 6 MuOE (Ch. 1 L27, L29, L68; Ch. 2 L181, L191, L219) and 1 DAiSEE licence (Ch. 4 L423).
- Items lost or no longer stated in full: see L3 (seeds 42 to 46), L4 (1,375/1,344; 3,740), M2.
- Removed on purpose, so not flagged:
  - the PCC and MSE text;
  - the LSTM "padded and masked" sentence;
  - the training-time metric;
  - the "Four changes" list. All four are now in L152, L140, L160 and L164.
- Removed as non-defining detail:
  - the 2,719/867/2,005 prose (Table 4.2 still has them);
  - the DAiSEE class counts in prose (Table 4.3);
  - the LSTM SD 0.0022 against 0.0129 (Ch. 5);
  - the "40 to 45 clips" translation of the margin;
  - the 4.79/1.70/1.05/−0.15 gains in prose (Table 5.x keeps 4.79 and 1.70).

## (c) Pointers

- Ch. 5 L225, "the three reasons given in Section~\ref{sec:scopelimitations}": `sec:scopelimitations` is Ch. 1 §1.3 (L60), and Ch. 1 L70 gives three reasons that match (single task, preliminary results only for this task, doubling of comparisons). OK.
- Ch. 1 L72 to `sec:rw-vlm`: Ch. 2 still holds goyal2026 (κ ≤ 0.10, 85 to 100%) and teotia2024. OK.
- Ch. 2 L139 to `sec:scopelimitations`: the hosted-model reason is in Ch. 1 L72. OK.
- Ch. 2 L193 to `sec:prelim`: Ch. 5 L58 and L76 hold the "highest mean macro F1 for all four" and "only RF significant" results. OK.
- Ch. 1 L92 to `sec:interpretation`: exists (Ch. 4 L299). OK.
- Ch. 3 to Ch. 4 pointers for the cue check (`sec:evaluation`), `sec:training` (LSTM reason, L226) and `sec:features`: all present.
- Ch. 4 to `sec:measures` (McNemar and 90% interval): both present in Ch. 3 §3.8 (L176 and L182).
- Issues: L5 only. No label was removed (label sets are identical pre and post).

## (d) Condensing accuracy

- M1 (graph network and TCCT-Net "outperformed").
- Ch. 3 L105: "cutoffs of a quarter to half a second" matches the abe2023 note (under 250 ms fast closure; over 500 ms microsleep).
- Ch. 3 L105: 0.9³ ≈ 0.73 and 0.9⁷ ≈ 0.48 are correct. "Evenly spaced ... miss it more often than not at three frames" is correct (about 0.7).
- Ch. 3 L107: the lee2022mindwandering "5 to 30 s" and head-turn confound match the note.
- Ch. 2 L102: MARLIN 66.5 against 67.6 (test) is unchanged; the 54.7 to 58.9 figures match TCCT-Net Table 1 (54.72, 57.57, 58.94; ResNet+TCN 50 frames, EfficientNet+LSTM 60 frames).
- Ch. 4 L160: the MediaPipe card (80°, under 50% visible) and Hammadi (30°) match the notes. Landmark error 2.62 to 3.24% against 2.56% human, on smartphone selfies, matches the notes.
- Ch. 1 L27: merged zhou, gandhi and almotairi sentence is accurate (the detail remains in Ch. 2, which is untouched).
- Ch. 1 L70: "the most balanced of the three binary tasks" is supported by Table 5.3 and DAiSEE (53.5 to 68.5% against 0.2 to 11.6%).
- Ch. 1 L62: the old three-sentence data paragraph was condensed without changing meaning.

## (e) Cross-chapter counts

All agree, with the exceptions in M1 to L5.
- Selection rules: six.
- Conditions: sixteen (Ch. 1 L66; Ch. 4 L29; Ch. 5 L118). Five rules × 3 budgets, plus SME at k = 3.
- Runs: 16 × 4 × 3 × 5 × 2 × 2 = 3,840 (Ch. 4 L234 and Ch. 5).
- Comparisons: 273 + 2 × 48 per dataset gives 1,188 (Ch. 4 L270; Ch. 5 L122).
- Combinations: "four ways" (Ch. 1 L64, Ch. 4 L29, Ch. 4 L234).
- Versions: five. Selectors: 5 group selectors per version, 25 per dataset (L214).
- §1.3 paragraph tags unchanged (Objectives 1 and 3; 2; 4; 2, 3 and 5).
- The abstract and §1.1 RQs are untouched.

## (f) LaTeX

Scratch build (copy of post-lean; ethics PDFs and past papers stubbed with a blank page, because the real forms are not in the frozen copy), `latexmk -pdf`, exit 0, 94 pages.
- No undefined references, no undefined citations, no multiply-defined labels.
- No Overfull boxes at all (not just over 10 pt).
- BibTeX: one pre-existing warning, "others not consistent with 6th ed." No new warnings.
- No label was removed or renamed; the cited-key set is unchanged (nothing became uncited).
- `\pending{}`: 7 (6 MuOE, 1 DAiSEE licence), same as before the edit. See (b) for lines.
- Style nits (L6): Ch. 2 L207, Ch. 4 L110, Ch. 4 L135.

---

## Checked and found correct

- No table rows, captions with numbers, hypotheses H1 to H4, objectives, RQs or the general objective changed. The only caption change is Figure 4.1, whose content moved to L29.
- Dataset-exclusion reasons in Ch. 1 L62 and Ch. 2 L62 are unchanged. The zhou2022keyframes, gandhi2023muoe and almotairi2026mff reviews (Ch. 2 L189 to L191) are unchanged.
- Intended changes (PCC and MSE, second-pass time per clip, blanket §4.1 sentence, SMOTE wording, "padded and masked" removal, standardization reason, 25 selectors) are all implemented consistently, and no other mention of PCC, MSE or training time remains.
- DAiSEE counts still cite their source in the Table 4.3 caption.
- Ch. 5 §5.3 "three reasons" pointer matches Ch. 1.
- The equivalence-margin reasons (1.2 points SD, ±1.4 CI, 2.39 to 4.79 range) agree with Table 5.x.
- The replicability procedure (Eq. `eq:replicability`, 16 conditions, at least 9, mean better in none) is intact.
