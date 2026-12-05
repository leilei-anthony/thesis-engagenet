# Topic D: prior frame selection in engagement detection (panel papers)

Date: 2026-12-02. The four local PDFs were read in full through text extractions supplied by the coordinator (scratchpad `papers-text/*.txt`, treated as data). Page references below are PDF page numbers. MuOE (Gandhi et al. 2023) is abstract-level only.

## 1. Summary

- The claim "frame selection has not been applied to engagement detection" is not defensible. Zhou et al. 2022 (content-based key frames) and Almotairi & Rawat 2026 (attention-plus-head-pose top-K) both select frames before the classifier. MuOE (abstract-level only) describes a "selector-based attention" frame selector.
- Zhou et al. 2022 is the only one of the three that compares its selector with another rule. Its comparison is one random frame per video (averaged over 10 runs) against about 3 key frames per video on average (Table II vs Table I). That is not an equal frame budget, and there is no position-based rule.
- Almotairi & Rawat 2026 keeps the top-8 of 16 uniformly sampled frames, ranked by a DINOv2 attention score on eyes and mouth multiplied by a yaw penalty. The text reports no ablation of selection against uniform or random selection. Its tables compare backbones (Table I) and prior work (Tables III, V), not selection rules. Its evaluation split is tiny (70 training and 20 validation videos).
- Almotairi & Rawat 2026 is the explainability paper: LIME and LRP heatmaps (Figs. 3, 5) and a frame-score figure with example frames (Fig. 2). Images are shown. The explanations were not used to test whether the selected frames matter.
- The two papers found by the user do not do frame selection. "Behavior-Guided Deep Learning for Student Engagement Recognition" (Ayman et al., ITC-Egypt 2026) runs every frame through a rule-based pipeline and takes a majority vote. "Engagement Prediction Method Based on Spatiotemporal Facial Feature Redistribution" (Zhu & Li, AICIT 2024) downsamples each video to 16 frames and reweights features spatially inside each frame.
- Across these papers, none compared content-based, position-based, and random selection at equal frame budgets. The gap statement can be narrowed as planned, with two caveats: MuOE's full text has not been read, and Resurreccion 2024 was not re-read here.
- The manuscript's current wording ("only two studies compared frame selection rules") should change. Zhou 2022 made a content-versus-random comparison, at unequal budgets.
- Policy status: none of the five papers is a journal or a top venue from the policy list. All are 2022 to 2026 "other conference" papers. They are suitable only for the narrow claim that selection has been tried.

## 2. Sources table

| Key | Authors | Year | Title | Venue (type) | DOI | Policy check | Supports |
|---|---|---|---|---|---|---|---|
| zhou2022keyframes | Zhurong Zhou, Danqing Pu, Fan Yang | 2022 | Engagement Detection of Online Learners Based on Key Frames | 2022 IEEE SmartWorld/UIC/ScalCom/DigitalTwin/PriComp/Metaverse/ATC, pp. 1065-1070 (other conference) | 10.1109/SmartWorld-UIC-ATC-ScalCom-DigitalTwin-PriComp-Metaverse56740.2022.00157 | 2021+, other conference | Content-based key-frame selection vs one random frame, DAiSEE |
| gandhi2023muoe | Saumya Gandhi, Aayush Fadia, Ritik Agrawal, Surbhi Agrawal, Praveen Kumar | 2023 | MuOE: A Multi-task Ordinality Aware Approach Towards Engagement Detection | PReMI 2023, LNCS 14301, pp. 70-79 (other conference) | 10.1007/978-3-031-45170-6_8 | 2021+, other conference | Learned "selector-based attention" (abstract-level only) |
| almotairi2026mff | Eman Almotairi, Danda B. Rawat | 2026 | Multi-Feature-Fusion Framework for Robust Learner Engagement Recognition in Virtual Environments | 2026 ICNC, pp. 1-7 (other conference) | 10.1109/ICNC68183.2026.11416935 | 2021+, other conference | Attention+pose top-K selection; XAI |
| ayman2026behavior | Khaled Ayman, Hussein Elsayed, Mohammed Arafah, Safaa M. Naeem, Ibrahim Sadek, Lamees N. Mahmoud | 2026 | Behavior-Guided Deep Learning for Student Engagement Recognition | 2026 International Telecommunications Conference (ITC-Egypt), pp. 426-430 (other conference) | 10.1109/ITC-EGYPT70422.2026.11765794 | 2021+, other conference | All-frames rule-based pipeline; no selection |
| zhu2024sfrnet | Weiwei Zhu, Xi Li | 2024 | Engagement Prediction Method Based on Spatiotemporal Facial Feature Redistribution | 2024 3rd Int. Conf. on AI and Computer Information Technology (AICIT), pp. 1-4 (other conference) | 10.1109/AICIT62434.2024.10730531 | 2021+, other conference | 16 downsampled frames; no selection |
| li2024refeip | Xi Li, Weiwei Zhu, Qian Li, Changhui Hou, Yaozong Zhang | 2024 | Re-Distributing Facial Features for Engagement Prediction with ModernTCN | Computers, Materials & Continua 81(1):369-391 (journal; indexing not checked) | 10.32604/cmc.2024.054982 | 2021+, journal | Probably the journal extension of SFRNet (relationship not verified; abstract also shows no frame selection) |

Metadata for rows 1, 3, 4, 5, 6 was matched against Crossref records. Row 2 (MuOE) was matched against Crossref for authors, title, pages and DOI. For the four local papers, the title, authors, venue and DOI printed on the PDF also match Crossref.

## 3. Details per source

### 3.1 Zhou, Pu & Yang 2022 (PDF pp. 1-6)

- **Task and data.** DAiSEE, "9068 video clips ... each video clip is 10 seconds long" (p.5, IV-B). Binary: engaged vs disengaged. Binarization rule (p.5): "engaged face images with the intensity values lower than 1 are given the label disengaged; or ... bored, confused, and frustrated and intensity values higher than 2 are given the label disengaged; other faces are labeled as engaged." Labels are applied to face images. The text states no train/test split, and no subject-independence.
- **Selection method (content-based, fixed, no labels).**
  - Face of each frame, LDP codes over 4 regions, PCA to 200 dimensions, cosine similarity (p.3-4).
  - "take the first frame of the video clip as the reference ... When the similarity result is less than -0.5, we think that the expression of the current frame has changed a lot" (p.4). That frame becomes the new reference. "all reference faces are selected as the Key Frames".
  - The frame count is adaptive, not fixed: "On average, 3 Key Frames are selected for each video" (p.5). The paper gives no distribution of counts.
  - No labels are used for selection. The threshold -0.5 and k=3 LDP directions are set by hand ("we empirically set k=3").
- **Motivation and prior practice.** The paper says earlier work picks one random frame or uses a time window: "most authors randomly select a frame from the video" (p.2). The selected frames are classified individually. Each prediction is spread over the neighbouring interval to give a video-level score (Eq. 7, p.4).
- **Model.** CNN (3 conv layers, 2 FC, softmax with two outputs, 48x48 input) and a linear SVM on the LDP histograms (p.4-5).
- **Results.**
  - Table I (key frames): SVM acc 0.7384 / F1 0.8420; CNN acc 0.7848 / F1 0.8595.
  - Table II (random selection): SVM 0.6805 / 0.8045; CNN 0.7301 / 0.8089.
- **Comparison with a baseline, equal budget?** The baseline is "we randomly select a face as a representative from all frames of the video ... Repeat ten times, and the average effect ... is shown in Table 2" (p.5). That is one frame per video against about three on average. Not an equal frame budget. No position-based rule (start-middle-end, uniform) is compared. No significance test. The random baseline takes the mean of 10 repeats, with no spread reported.
- **Explainability.** None. Figs. 8-9 show expression-change frequency and an engagement "spectrogram", which are visualizations of predictions, not explanations.
- **Other.** F1 values of 0.84-0.86 against accuracies of 0.73-0.78 suggest a majority-positive test set. The class balance is not reported.

### 3.2 Gandhi et al. 2023 (MuOE): ABSTRACT-LEVEL ONLY

- Verified by Crossref: title, five authors, LNCS (Pattern Recognition and Machine Intelligence), 2023, pp. 70-79, DOI 10.1007/978-3-031-45170-6_8.
- From a search-engine summary of the abstract, not from the abstract page itself: transformer with "a novel selector-based attention mechanism" that picks important video frames; 57.65% accuracy (Top-2 95.07%) on DAiSEE. The number of selected frames, the selector's training, any comparison with uniform or random selection, and the label setup are unknown. The "learned" status of the selector is an inference.
- The Springer page redirected to a login/cookie page and could not be read. PDF arrives later; rerun this section then.

### 3.3 Almotairi & Rawat 2026 (PDF pp. 1-7)

- **Data and labels.**
  - EmotiW2023-EngageNet: "11,206 video clips with four engagement levels ... the two higher levels were merged as 'Engaged' and the two lower levels as 'Not-Engaged'" (p.4). This differs from the thesis binarization (Highly-Engaged vs the rest).
  - DAiSEE: "9,086 video clips" (Crossref and other papers give 9,068); engagement vs the merged other three states (p.4).
  - Split (p.4): "we selected balanced subsets ... we used 70 training videos and 20 validation videos"; "a fixed 20% validation split rather than k-fold"; "splits were performed at the subject level". A test set is mentioned but its size is not given. Results are therefore on a very small, balanced subset.
- **Selection method (content-based, heuristic, no labels in the scoring).**
  - "For each uniformly sampled frame f_t, DINOv2 outputs ... attention map" and score s_t = attention mass inside an eyes-and-mouth ROI / total attention (Eq. 1, p.3). Score refined with head pose: s'_t = s_t * exp(-alpha*|yaw_t|) (Eq. 2).
  - "The frames are ranked by s'_t, and the top-K are selected" (p.3). "From each video, 16 frames were uniformly sampled, and the DoVx framework further refined these by selecting the top-8 most informative frames" (p.4).
  - Scores also weight the pooling (Eq. 4, softmax with temperature tau). alpha and tau are hyperparameters; their values are not reported in the text.
  - So the final budget is 8 frames, chosen from a uniform pool of 16.
- **Features and model.** DINOv2 768-d embeddings plus yaw, pitch, roll (771-d), attention-weighted pooling plus weighted deltas, then a lightweight MLP trained with cross-entropy (pp. 3).
- **Comparison with other selection.** Section III claims "Unlike prior works that uniformly aggregate all frames, our method focuses on the most relevant frames" (pp. 2-3). The results section has no table or figure comparing the selector with uniform, random, or all-frame input. Table I (EmotiW) compares backbones, Fig. 4 backbones on DAiSEE, Tables III and V compare accuracy with other papers' reported numbers. Nothing in the text isolates the selection effect. The "DoVx framework" is not defined, and "explanation-guided refinement" (p.5) is not described.
- **Results.** EmotiW2023: Table II accuracy 0.88 (macro P/R/F1 0.88/0.90/0.87). Table I, DINOv2 baseline alone: accuracy 0.75. DAiSEE: Table IV accuracy 0.75 (macro F1 0.75). Tables III and V compare these with other studies' numbers that use different splits and tasks, so those are not like-for-like.
- **Explainability.** Section III-D lists critical-frame attribution, spatial attribution (LIME, LRP), behavioural attribution, concept-level attribution. Results: Fig. 2 shows top-ranked frames with importance scores and a score histogram; "frames where the learner maintains a frontal head pose with clear visibility of the eyes and mouth consistently receive higher scores" (p.4). Fig. 3 shows LRP heatmaps (simple DINOv2 baseline vs proposed model); Fig. 5 shows LIME maps: "saliency maps consistently highlight the eyes and mouth" (p.5-6). Images are shown (in the figures; not viewable in the text extraction). The "concept-level" and "behavioural" attributions are described but no result for them is shown in the text.
- **Policy.** 2026 other conference.

### 3.4 Ayman et al. 2026, "Behavior-Guided Deep Learning for Student Engagement Recognition" (PDF pp. 1-5)

- **Identification.** Title, six authors (Department of Biomedical Engineering, Helwan University, Cairo), ITC-Egypt 2026, pp. 426-430, DOI 10.1109/ITC-EGYPT70422.2026.11765794 printed on the PDF; Crossref matches.
- **Frame handling: no selection.** "Each video frame passes through the entire pipeline; thus, the engagement level of a whole clip is determined by summing the outputs of all video frames and then applying majority voting" (p.2). Pipeline: YOLOv8n face detection, HSEmotion emotion class, Hopenet yaw/pitch, hand-written rules (Table I of the paper). Rule-based, no training of the pipeline.
- **Data and labels.** DAiSEE, binary. The clip label is the majority of frame-level labels: "If most of the frames in the video are engaged, i.e., greater than or equal to 50%, we use Engaged" (p.2). It also says "Very Low and Low" = Not Engaged, "High and Very High" = Engaged. These two descriptions are not obviously consistent. The evaluation uses "1,784 video clips" (p.4), no further split description.
- **Results.** Accuracy 94.17%, precision 95.49%, recall 98.53%, F1 96.98% (p.4, Table II) against a prior pipeline at 90.25%. The paper's own confusion matrix reports "1671 out of 1696" engaged correct and "only 9 out of 88" not-engaged correct, with ROC AUC 0.6355. So the high accuracy reflects a 95%-engaged test set and about 10% recall on the Not-Engaged class. Useful as a cautionary example about class 0/minority-class reporting.
- **Explainability.** The abstract claims interpretability as a motivation ("black box"); the explanation is the rule table itself. No attribution method or images. There is no quantitative ablation despite the "Ablation study" heading (Section V is prose only).
- **Relevance.** Not a selection study. Use it, if at all, as an all-frames, no-selection pipeline example, or not at all.

### 3.5 Zhu & Li 2024, "Engagement Prediction Method Based on Spatiotemporal Facial Feature Redistribution" (PDF pp. 1-4)

- **Identification.** Two authors (Wuhan Institute of Technology), AICIT 2024, DOI 10.1109/AICIT62434.2024.10730531, pp. 1-4 per Crossref. Model name SFRNet.
- **Frame handling: no selection.** "Videos are downsampled to obtain a tensor of size 16 x C x 112 x 112 as input" (p.3). The sampling rule (uniform or other) is not stated. MTCNN face crops; ResNet-18; LKA spatial attention and FOWD feature re-weighting inside each frame (spatial, not across frames); "facial affinity enhancement" with an EWMA of shared features; ModernTCN over the 16 frame vectors.
- **Data.** NEVD (own near-infrared set: 25 students, four 4-minute videos each) and DAiSEE (9068 clips, four levels). Four-class classification; the split is not described in the text.
- **Results.** Table I (NEVD): 90.8% at 16 frames; Table II (DAiSEE): 61.2% at 16 frames. Ablation (Table III): baseline 87.4/58.7, +LKA 88.9/59.8, +FOWD 90.5/61.0, +FAE 90.8/61.2 (NEVD/DAiSEE). Tables I-II list the frame count of each competing method (64, 32, 16, 10), which is a compute comparison across different architectures, not a controlled selection comparison.
- **Explainability.** None.
- **Relation to Li et al. 2024 (CMC).** The CMC article reports the same numbers (90.8% NEVD, 61.2% DAiSEE) and the same module names (LKA, FOWD, ModernTCN), with authors Li, Zhu, Li, Hou, Zhang. It is very likely the journal extension, but I did not read its full text or verify the link. Prefer the journal version for citation if it is used (policy: journal, 2021+).

## 4. Synthesis: has anyone compared content-based vs position-based vs random selection at equal frame budgets?

What has been done (from the full texts read):
- Zhou 2022: content-based selection (variable, about 3 frames) against random single-frame selection (1 frame), DAiSEE, binary. Differences: 0.7848 vs 0.7301 (CNN), 0.7384 vs 0.6805 (SVM). The budgets differ (3 vs 1), there is no position-based arm, no learned arm, and no test of significance.
- Almotairi & Rawat 2026: heuristic attention+pose top-8 of 16 uniform frames. No selection ablation is reported in the text. Selection is described as an improvement but not isolated.
- MuOE 2023: learned selector on DAiSEE (abstract-level). Comparison with other rules unknown.
- Ayman 2026 and Zhu & Li 2024: no frame selection (all frames; 16 downsampled frames).

What has not been done (among the papers examined here): a controlled comparison of content-based, position-based, learned, and random selection at identical frame budgets (for example k = 3, 5, 7) on the same features, model, split, and labels, with paired significance tests. Caveats: MuOE's full text, the Zhou 2022 supplementary details not in the paper, and Resurreccion 2024 were not checked in this pass.

Suggested gap statement (one paragraph):
"Frame selection has been used in engagement detection: Zhou et al. (2022) kept expression-change key frames (about three per DAiSEE clip) and Almotairi and Rawat (2026) kept the eight highest-scoring of 16 uniformly sampled frames, while Gandhi et al. (2023) describe a selector-based attention mechanism. In the studies we examined, selection was compared with at most one baseline and not at equal frame budgets: Zhou et al. compared about three key frames with a single random frame, and Almotairi and Rawat report no selection ablation. To our knowledge, no study has compared content-based, position-based, learned, and random selection at equal frame budgets on the same features, model, and split with paired significance tests. This thesis addresses that comparison."
(Soften "to our knowledge" and the MuOE clause until its full text is read.)

Suggested Table 2.4 rows (Work | Data | Frames reaching the model | Rules compared):
- Zhou et al. (2022) | DAiSEE, binary (frame-level relabelling) | adaptive, about 3 per clip (mean); baseline 1 | content-based key frames (expression change) vs one random frame; unequal budget
- Gandhi et al. (2023) | DAiSEE | not verified (abstract-level) | learned selector attention; other rules not verified
- Almotairi & Rawat (2026) | DAiSEE and EngageNet, binary (two-and-two merge) | 8 of 16 uniformly sampled | attention+head-pose top-K; no selection ablation reported
- Zhu & Li (2024) | NEVD, DAiSEE (four-class) | 16, downsampled | none (no selection)
- Ayman et al. (2026) | DAiSEE, binary | all frames, majority vote | none
- Resurreccion (2024) and the preliminary study: keep the existing rows (not re-read in this pass).

## 5. Suggested BibTeX (verified metadata)

```bibtex
@inproceedings{zhou2022keyframes,
  author    = {Zhou, Zhurong and Pu, Danqing and Yang, Fan},
  title     = {Engagement Detection of Online Learners Based on Key Frames},
  booktitle = {2022 IEEE SmartWorld, Ubiquitous Intelligence \& Computing, Scalable Computing \& Communications, Digital Twin, Privacy Computing, Metaverse, Autonomous \& Trusted Vehicles},
  year      = {2022},
  pages     = {1065--1070},
  doi       = {10.1109/SmartWorld-UIC-ATC-ScalCom-DigitalTwin-PriComp-Metaverse56740.2022.00157}
}
@inproceedings{gandhi2023muoe,
  author    = {Gandhi, Saumya and Fadia, Aayush and Agrawal, Ritik and Agrawal, Surbhi and Kumar, Praveen},
  title     = {{MuOE}: A Multi-task Ordinality Aware Approach Towards Engagement Detection},
  booktitle = {Pattern Recognition and Machine Intelligence (PReMI 2023)},
  series    = {Lecture Notes in Computer Science},
  volume    = {14301},
  year      = {2023},
  pages     = {70--79},
  doi       = {10.1007/978-3-031-45170-6_8}
}
@inproceedings{almotairi2026mff,
  author    = {Almotairi, Eman and Rawat, Danda B.},
  title     = {Multi-Feature-Fusion Framework for Robust Learner Engagement Recognition in Virtual Environments},
  booktitle = {2026 International Conference on Computing, Networking and Communications (ICNC)},
  year      = {2026},
  pages     = {1--7},
  doi       = {10.1109/ICNC68183.2026.11416935}
}
@inproceedings{ayman2026behavior,
  author    = {Ayman, Khaled and Elsayed, Hussein and Arafah, Mohammed and Naeem, Safaa M. and Sadek, Ibrahim and Mahmoud, Lamees N.},
  title     = {Behavior-Guided Deep Learning for Student Engagement Recognition},
  booktitle = {2026 International Telecommunications Conference (ITC-Egypt)},
  year      = {2026},
  pages     = {426--430},
  doi       = {10.1109/ITC-EGYPT70422.2026.11765794}
}
@inproceedings{zhu2024sfrnet,
  author    = {Zhu, Weiwei and Li, Xi},
  title     = {Engagement Prediction Method Based on Spatiotemporal Facial Feature Redistribution},
  booktitle = {2024 3rd International Conference on Artificial Intelligence and Computer Information Technology (AICIT)},
  year      = {2024},
  pages     = {1--4},
  doi       = {10.1109/AICIT62434.2024.10730531}
}
@article{li2024refeip,
  author  = {Li, Xi and Zhu, Weiwei and Li, Qian and Hou, Changhui and Zhang, Yaozong},
  title   = {Re-Distributing Facial Features for Engagement Prediction with {ModernTCN}},
  journal = {Computers, Materials \& Continua},
  volume  = {81},
  number  = {1},
  pages   = {369--391},
  year    = {2024},
  doi     = {10.32604/cmc.2024.054982}
}
```
The MuOE volume number 14301 comes from the task brief; Crossref's response did not show the volume in my fetch summary.

## 6. Could not confirm

- MuOE: the abstract text itself, selector design, number of frames, any comparison with uniform/random selection (Springer redirected to a login page; PDF pending).
- Whether Li et al. 2024 (CMC) is the journal version of Zhu & Li 2024 (very likely from matching names and numbers, but not checked in full text).
- Zhou 2022: train/test split, class balance, the distribution of key-frame counts, spread of the 10 random repeats.
- Almotairi & Rawat 2026: alpha, tau values; the meaning of "DoVx" and "explanation-guided refinement"; test set size; whether a selection ablation exists outside the text read; the images in Figs. 2, 3, 5 were not viewed (text extraction only).
- Venue rankings and quartiles were not checked.
- Resurreccion 2024 and the preliminary study were not re-read; statements about them rely on the task brief.

## 7. URLs and files read

- Local text extractions of the four PDFs (scratchpad `papers-text`; originals in `dlsu-manuscript/references/`).
- https://api.crossref.org/works/10.1109/ITC-EGYPT70422.2026.11765794
- https://api.crossref.org/works/10.1109/AICIT62434.2024.10730531
- https://api.crossref.org/works/10.1109/ICNC68183.2026.11416935
- https://api.crossref.org/works/10.1007/978-3-031-45170-6_8
- https://api.crossref.org/works?query.bibliographic=Engagement+Detection+of+Online+Learners+Based+on+Key+Frames&rows=2
- https://api.crossref.org/works/10.32604/cmc.2024.054982
- https://www.techscience.com/cmc/v81n1/58326 (abstract of Li et al. 2024)
- Search results only (not opened): MuOE Springer page, dblp record for Zhou 2022.
