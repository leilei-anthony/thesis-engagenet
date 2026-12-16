# Answers for the Research Ethics Forms (Appendix A)

Updated 16 Nov 2026 (second version).

**The forms are now your Word files in `ethics-forms/filled/`.** They replace the template PDFs:

| File | What it is | Pages |
| :-- | :-- | --: |
| `sityar-ethics-review-form.docx` | Research/Project Ethics Review Form (ver. Oct2024c). The current version of the clearance form for proposals. | 4 |
| `sityar-general-ethics-checklist.docx` | General Research Ethics Checklist | 3 |
| `sityar-checklist-a.docx` | Checklist A (Human Participants) | 7 |

**How Appendix A uses them**
- Appendix A includes the PDF of each file, exported with Word.
- Your versions from before my edits are in `ethics-forms/filled/before-claude/`.
- **If you edit a form:**
  1. Edit the `.docx` in Word.
  2. Save it as PDF under the same name (File → Save As → PDF).
  3. Rebuild `main.pdf`.

Your decisions (16 Nov):
- no conflict of interest;
- the preliminary processing (June to July 2026) is disclosed;
- the smoke test runs only after approval.

---

## 1. Ethics Review Form: what I filled in

**Header**
- I left your entries alone except for two typos:
  - "Master of **of** Science" became "Master of Science";
  - the end date "Apr 30, **2026**" became "Apr 30, **2027**". It was earlier than the start date.
- **[Check]** The name reads "Sityar, Lester Anthony Jr. Hill". If Hill is your middle name, the usual order is "Sityar, Lester Anthony Hill Jr.".

**PROTOCOL table.** The middle column is the answer, and the right column is the reference document with page numbers.
- **Proposal pages** are the printed page numbers in `main.pdf`.
- **Checklist A pages** are those of `sityar-checklist-a.pdf`, where the pre-existing-data section is on pages 6–7.

| Row | Answer (summary) | Reference |
| :-- | :-- | :-- |
| Target participants | (Your wording, 16 Nov) Existing recordings of the 127 adults (18 to 37) in EngageNet, filmed by webcam while watching instructional videos. | Checklist A, pp. 1 and 6–7; Proposal §4.2.1, p. 34; Singh et al. (2023), §3 |
| Data to be used / collected | (Your wording, 16 Nov) No new data. About 11,300 ten-second EngageNet clips with their observer-assigned engagement levels. | Checklist A, pp. 1 and 6–7; Proposal §4.2, p. 34; §4.3, p. 37 |
| Brief procedure | Offline, and only after approval: (1) scan frames and keep those with a face; (2) choose 3/5/7 frames per rule; (3) remove the background and compute features; (4) train four classifiers and test them on unseen clips; (5) compare the rules with statistical tests. | Proposal §§4.3–4.6, pp. 37–47; Algorithms 5.1–5.2, pp. 57–58; Checklist A, p. 1 |
| Potential risks | No physical or psychological risk (no contact). (1) Identification through faces or landmark coordinates; (2) breach of the dataset licence; (3) misuse of results to judge individual students. | Proposal §4.7, pp. 47–48; Checklist A, pp. 6–7 |
| Terms of use / licensing | EngageNet Dataset User Agreement: academic, non-commercial; signed 19 June 2026, with Dr. Azcarraga as additional researcher; its restrictions listed. RA 10173. Tools, run locally: MediaPipe and OpenCV (Apache 2.0), rembg and ONNX Runtime (MIT), PyTorch and scikit-learn (BSD-3-Clause). | EngageNet Dataset User Agreement (attached); Proposal §4.7, p. 47 |
| Safeguards | (1) Local storage only, out of version control, never shared; (2) originals never altered; (3) no images of participants anywhere; (4) aggregate reporting only; (5) no clip sent to any online or AI service; (6) no processing, including code tests, until approval. | Proposal §4.7, pp. 47–48; §1.3, p. 5; Checklist A, p. 1 |
| Other concerns | (1) The earlier processing is disclosed; (2) consent: the dataset paper says consent was requested for the scope of usage; the information statement "is being requested" from the owners; (3) demographic differences are not evaluated, and the classifiers are not for decisions about individuals. | Proposal §4.7, p. 48; §5.1.2, p. 51; Table 5.4, p. 56; Singh et al. (2023), §3.1 |

**Your edits (16 Nov, after mine):** you shortened the Target participants and Data rows, put Doc Jay's name on the adviser signature line, and the form now fits on 3 pages.

**Panel's decision boxes:** the template drew them as "€", a font artifact. They now show as ☐. Everything below PROTOCOL (the panel's comments, decision, justification and signatures) is for the panel.

**Facts behind the answers**
- **Licences:** checked in the installed packages' metadata.
- **Proposal page numbers:** taken from `main.toc` and the PDF.
- **EngageNet facts:** from the paper (arXiv 2302.00431) and the signed agreement.

---

## 2. Checklist A: what I added

- **Source of data:** ✔ item 2 (pre-existing data). Neither item had been checked.
- **Page 6, dataset:** "EngageNet (Singh et al., 2023, ICMI '23): about 11,300 ten-second webcam clips of 127 participants, labeled with four engagement levels".
- **Page 6, approval authority** (under your ✔ No): "EngageNet dataset licensors (A. Dhall and M. Singh), through the EngageNet Dataset User Agreement signed 19 June 2026 (attached)".

**Your other answers were already complete.** These are publicly available? No; collected for this study? No; sensitive data? No; identifiers? Yes, Indirect; new data? No.

**I did not change these. Please look at them:**
1. **The description (page 1)** now reads "…Results are reported and no image of a participant appears in any document." It looks as if "only in aggregate," was dropped. Suggested: "Results are reported only in aggregate, and no image of a participant appears in any document."
2. **The new-data-only section (page 2)** has "Online and through recommended Experts" in the recruitment row. You collect no new data, so this row should be empty.
3. **Clipped text on page 2** ("ou checked this item…"): this comes from the template itself; your original file shows it too. Leave it, or fix the indentation in Word if you like.

---

## 3. General Ethics Checklist: complete as you filled it

**Update 16 Nov (late):** you replaced it with a new version, `sityar-general-ethics-checklist.pdf`, exported from Google Docs. There is no Word file for it any more, so edit it in Google Docs and export it again under the same name.

**Answers**
- Yes: human participants (1.A–1.C No); documents not in the public domain; secondary data needing permission.
- No: animals, wildlife, infectious agents, toxic substances.
- [✔] No conflict of interest.

**Note:** the two "Yes" answers on non-public documents and secondary data ask for "certification that permission … was granted". The signed EngageNet agreement is that certification, so attach it.

---

## 4. E-mail to the EngageNet authors (you send it)

The Ethics Review Form says the participant information statement "is being requested". Send this **before** you submit, or change the wording.

**To:** Dr. Abhinav Dhall. Use the contact on the EngageNet page linked in the user agreement.

**Subject:** EngageNet: participant information statement for an ethics review

> Dear Dr. Dhall,
>
> I am a BS-MS Computer Science student at De La Salle University, Manila, working under Dr. Judith Azcarraga. We obtained access to EngageNet through your request form and signed the EngageNet Dataset User Agreement on 19 June 2026.
>
> Our university's research ethics committee asks for the information given to participants when the data were collected, that is, the consent form or information sheet. Your paper notes that participants' consent was requested for the scope of usage of the data (Singh et al., 2023, Section 3.1). Would you be able to share a copy of that form or sheet, or a short statement of what participants agreed to? It will be used only for the ethics review.
>
> Thank you very much.
>
> Sincerely,
> Lester Anthony Sityar Jr.
> De La Salle University, Manila

---

## 5. Before you submit

1. Fix or confirm the items flagged in §1 (name order) and §2 (items 1 and 2). Then re-export those PDFs from Word.
2. Send the e-mail in §4.
3. Attach these to the submission. **Update 16 Nov:** you also put the signed user agreement in Appendix A. It is included from `EULA_EngageNet_signed-flat.pdf`, a copy whose typed entries are flattened into the page, because LaTeX drops PDF annotations:
   - the signed user agreement (`docs/EULA_EngageNet_signed.pdf`);
   - the information statement once received, or until then a one-page note quoting Singh et al. (2023), §3.1.
4. Signatures: the adviser and panel sign the Ethics Review Form at or after the defense. Sign wherever the checklists ask for your signature.
5. Run nothing on the clips, including the smoke test, until the review approves the study.

## 6. Additions after the defense (2 Dec): DAiSEE and the new analyses (you edit the Word forms)
**14 Dec: §7 replaces this list for the forms.** It drafts the DAiSEE, procedure and page-reference changes. The quality check, the cue check and the convolutional network's face images below were left out of the forms (your call, 14 Dec).

The forms currently describe EngageNet only. DAiSEE is now a second dataset (§4.2), so each form needs these changes.

- **Ethics Review Form, PROTOCOL table:**
  - **Data source:** add "DAiSEE (Gupta et al., 2016), obtained under its license for earlier work (PERSUASIVE 2026, TENCON 2026). The license allows research use only, forbids giving the images to second parties, and requires citing Gupta et al. and Kamath et al. (2016)."
  - **Data type:** webcam videos of identifiable people, as for EngageNet.
  - **Processing:** the same two-pass extraction, plus features computed by a fixed pretrained network from each selected frame (learned arm). Only the proponent's computer is used, and no data is sent to an external service.
  - **Quality check:** the proponent views landmark overlays on 100 random selected frames per split, on the proponent's computer only. Nothing is saved or published.
  - **Cue check (added 3 Dec):** the proponent also views about 400 frames (200 per dataset, training splits) and marks whether the participant looks away, has the head turned away, or has the eyes closed, without seeing the cue values. Viewed on the proponent's computer only; only the agreement figures are reported. **Update the Word forms to mention this.**
  - **Reporting:** aggregate only, with no images. The explainability analyses are aggregate too (§4.6.11). The small CNNs of the check in §4.6.10 are trained on face images, so they stay on the proponent's computer under the same restrictions and are never shared.
- **Checklist A:** list DAiSEE next to EngageNet as the pre-existing data, and name its approval authority. The terms name the copyright holder as Vineeth Balasubramanian.
- **Appendix A:** add the DAiSEE terms you accepted, as you did for the EngageNet agreement.
- **The DAiSEE terms (you sent them on 5 Dec), answered:**
  - Permitted use: research purposes only.
  - Redistribution: the images may not be given to second parties.
  - Images in publications: only of the subjects the terms list, with "© Vineeth Balasubramanian". The study shows no images, so this doesn't arise.
  - Coverage: the terms apply to any paper that uses the database, not to particular studies, so they cover the thesis.

  §4.7 now states these terms, and the `\pending` there is gone.

---

## 7. Revised text, 14 Dec: DAiSEE, procedure and tools, page references

You asked for three fixes:
- add DAiSEE to every form;
- make the procedure and tools match the study as it now runs;
- update the page references.

Everything else stays as it is. Paste the text below into the Word files, export each one to PDF under the same name, then rebuild `main.pdf`.

**Where the facts come from**
- **Page numbers:** the printed pages of `main.pdf` as built on 14 Dec (125 pp.). If the manuscript changes before you submit, the page numbers have to be checked again.
- **DAiSEE participants and consent:** Gupta et al. (2016), §3.1.
- **Clip counts:** Tables 4.2 and 4.3.
- **Licences:** the packages installed in the `thesis-engagenet` environment.

### 7.1 Ethics Review Form, PROTOCOL table

Each row gives the new text for the middle column, and then the new right-hand column.

**Target participants** (DAiSEE added)
```text
The study uses existing recordings from two datasets, filmed by webcam while the participants watched learning videos:
1. EngageNet: 127 adults (aged 18 to 37) watching instructional videos (Singh et al., 2023).
2. DAiSEE: 112 students (aged 18 to 30) watching e-learning videos (Gupta et al., 2016).
```
```text
Checklist A, pp. 1 and 6–7
Proposal §4.2.1, p. 36
Proposal §4.2.2, p. 38
Singh et al. (2023), §3
Gupta et al. (2016), §3.1
```

**Data to be used / collected** (DAiSEE added. The counts are the clips used, as given in Tables 4.2 and 4.3.)
```text
No new data will be collected.
Used: the labeled ten-second clips of both datasets, with their annotated engagement levels: 11,206 EngageNet clips and 8,571 DAiSEE clips. Clips without an engagement level are not used.
```
```text
Checklist A, pp. 1 and 6–7
Proposal §4.2, pp. 36–39
Tables 4.2 and 4.3, p. 38
```

**Brief procedure.** This row changes in four places:
- background removal is gone;
- the learned arm is added;
- there are now three classifiers, plus the network check;
- there is a learned selector, and the steps are repeated on each dataset.
```text
All steps run on the proponent’s computer, and only after ethics approval. Steps 1 to 5 are carried out separately for each dataset.
1. Scan every second frame of each clip with MediaPipe and keep the frames in which a face is detected.
2. Choose 3, 5, or 7 frames with each frame selection rule, one of which is a selector trained on the training labels.
3. Compute two sets of features for the chosen frames: MediaPipe facial landmarks, blendshape scores, and body pose, and the features of a fixed pretrained network (EmotiEffNet-B0) from a crop of the face.
4. Train three classifiers (an MLP, an SVM, and a Random Forest), and a small convolutional network as a check, and test them on clips they were not trained on.
5. Compare the selection rules with statistical tests.
```
```text
Proposal §§4.3–4.6, pp. 39–59
Algorithms 5.1–5.2, pp. 68–69
Checklist A, p. 1
```

**Potential risks.** One word changes in item 2. The rest stays as it is.
- Before: `2. Breach of the dataset licence, for example by sharing clips or showing frames.`
- After: `2. Breach of either dataset’s licence, for example by sharing clips or showing frames.`
```text
Proposal §4.7, pp. 59–60
Checklist A, pp. 6–7
```

**Applicable Terms of Use or Licensing Agreement.** This row changes in three ways:
- the DAiSEE licence is added;
- rembg and ONNX Runtime are removed, since the study no longer uses them;
- EmotiEffLib and imbalanced-learn are added.

The EngageNet paragraph and the Law line are your current text.
```text
Data:
1. EngageNet Dataset User Agreement (academic, non-commercial, not-for-profit licence), signed 19 June 2026, with Dr. Judith Azcarraga as additional researcher. It forbids redistributing, republishing, or disseminating the data and modifying the database, forbids any use of frames that could cause a participant embarrassment or mental anguish, and requires publications to cite Singh et al. (2023).
2. DAiSEE licence, accepted by the proponent when obtaining the dataset for earlier work (PERSUASIVE 2026 and TENCON 2026 papers). It permits use for research purposes only and forbids providing the images to second parties. Publications may show images only of the subjects it lists, with the notice “© Vineeth Balasubramanian”, and must cite Gupta et al. (2016) and Kamath et al. (2016).
Law: Philippine Data Privacy Act of 2012 (Republic Act No. 10173).
Tools, all run locally: MediaPipe, OpenCV, and EmotiEffLib with its pretrained EmotiEffNet-B0 network (Apache 2.0), PyTorch and scikit-learn (BSD-3-Clause), and imbalanced-learn (MIT).
```
```text
EngageNet Dataset User Agreement (attached)
DAiSEE licence terms (attached)
Proposal §4.7, p. 59
Proposal §4.3, p. 42 (EmotiEffLib licence)
```

**Steps to safeguard the participants and/or data.** Item 1 now names both datasets. Items 2 to 6 stay as they are.
- Before: `1. Clips and all derived data are stored only on the proponent’s computer, kept out of version control, and never shared.`
- After: `1. The clips of both datasets and all derived data are stored only on the proponent’s computer, kept out of version control, and never shared.`
```text
Proposal §4.7, pp. 59–60
Proposal §1.3, p. 6
Checklist A, p. 1
```
§1.3 moved from p. 5 to p. 6. That page says why no clip goes to a hosted model.

**Other concerns and considerations.** Items 1 and 3 stay as they are. Item 2 keeps its EngageNet sentences unchanged and gets one DAiSEE sentence at the end. This is the only place where the DAiSEE fix touches the consent item. Drop the sentence if you want that item left exactly as it is.
- Add at the end of item 2: `For DAiSEE, the dataset’s paper states that all participants gave signed consent for their recordings to be distributed for use by the research community.`
```text
Proposal §4.7, p. 60
Proposal §5.1.2, p. 62
Table 5.4, p. 67
Singh et al. (2023), §3.1
Gupta et al. (2016), §3.1
```

### 7.2 Checklist A

**Page 1, description.** Make three replacements. The rest of the paragraph and the Disclosure stay as they are.

1. Replace:
   ```text
   The study uses EngageNet (Singh et al., 2023), a pre-existing set of about 11,300 ten-second webcam clips of 127 adults (aged 18 to 37) watching instructional videos, each labeled by observers with one of four engagement levels.
   ```
   with:
   ```text
   The study uses two pre-existing datasets of ten-second webcam clips, each clip labeled with one of four engagement levels: EngageNet (Singh et al., 2023), about 11,300 clips of 127 adults (aged 18 to 37) watching instructional videos, and DAiSEE (Gupta et al., 2016), 9,068 clips of 112 students (aged 18 to 30) watching e-learning videos.
   ```
2. Replace:
   ```text
   Access was granted by the dataset owners through their request form and the EngageNet Dataset User Agreement (signed 19 June 2026; academic, non-commercial use only).
   ```
   with:
   ```text
   Access to EngageNet was granted by the dataset owners through their request form and the EngageNet Dataset User Agreement (signed 19 June 2026, for academic, non-commercial use only). DAiSEE is used under its licence (research use only), which the proponent accepted when obtaining it for earlier work.
   ```
3. Replace:
   ```text
   The facial landmark positions of these frames are kept to choose a few frames, and facial landmarks, blendshape scores, and upper-body pose are then computed for the chosen frames only. Classifiers are trained on these features.
   ```
   with:
   ```text
   The facial landmark positions of these frames are kept to choose a few frames. Two sets of features are then computed for the chosen frames only: facial landmarks, blendshape scores, and upper-body pose from MediaPipe, and the features of a fixed pretrained network (EmotiEffNet-B0) from a crop of the face. Classifiers are trained on each set of features.
   ```

**Page 6, the dataset.** Keep the EngageNet line and add:
```text
DAiSEE (Gupta et al., 2016): 9,068 ten-second webcam clips of 112 students, labeled with four levels of engagement, boredom, confusion, and frustration. Only the engagement labels are used.
```

**Page 6, the approval authority** (under your ✔ No). Keep the EngageNet line and add:
```text
DAiSEE: its licence, accepted by the proponent when obtaining the dataset. The copyright holder named in it is Vineeth Balasubramanian (attached).
```

**The other ticks hold for DAiSEE too, so none of them change:**
- not public without approval;
- not collected for this study;
- no sensitive data;
- indirect identifiers (its participants have anonymous 3-digit ids);
- no new data.

**After editing:** if the longer description pushes text onto page 2, the pre-existing-data section may move off pp. 6–7. Check that, and fix the "Checklist A, pp." references in §7.1 if it moved.

### 7.3 General Ethics Checklist
- **No text change.** The form names no dataset.
- Items 2 and 3 ask for certification of permission. That is now the EngageNet agreement **and** the DAiSEE terms, so attach both.

### 7.4 Appendix A: the DAiSEE terms
- **You need to supply the file.** Neither the repo nor `Desktop/dlsu-thesis` has a copy of the DAiSEE terms. Save the terms you received as a PDF, for example `ethics-forms/filled/DAiSEE_license_terms.pdf`.
- Then add this to `appendix_A.tex`, after the EngageNet agreement:
```latex
%-- 14 Dec 2026: the DAiSEE licence terms (the approval authority for DAiSEE named in Checklist A and the
%-- Ethics Review Form).
\includepdf[pages=-, scale = 0.9, pagecommand={}, offset = -30 0]{ethics-forms/filled/DAiSEE_license_terms.pdf}
```
- Appendix A will grow, so the pages of Appendices B to D move. Nothing in the forms points to them.
