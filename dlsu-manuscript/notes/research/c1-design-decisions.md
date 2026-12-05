# C1: Sources for each design decision in the method (researched 2026-12-02)

Scope: chapter_4 §4.3 to §4.6 and chapter_3 §3.4 to §3.8 decisions. I read chapter_4.tex lines 124 to 263 (feature extraction, selection rules, training, evaluation). I did not read chapter_3.tex or chapter_2.tex in full, so I did not check which of these sources are already cited there. In myreferences.bib I only checked the key list, and `wang2016`, `korbar2019`, `adams2007`, `truong2020`, `chawla2002`, `dietterich1998`, `holm1979`, `lakens2017`, `dror2017`, `demsar2006`, `efron1993` and `mcnemar1947` are already there.

"Verified" means I opened the publisher, arXiv, ACL, PMLR or Crossref record and the metadata matched. Anything weaker is labelled.

## 1. Summary

1. **Decisions 1 and 2 (every-second-frame scan, 640 px, centering, 5-point smoothing, `distance=7`, top-k):** I found no 2021+ journal or top-venue source that supports any of these specific values. The only supports are the scipy `find_peaks` documentation (distance semantics) and MediaPipe's documentation (the landmark model resizes its input to 256 x 256 internally). State them as fixed, untuned engineering choices, with the reason.
2. **Changepoint method (decision 2):** Truong, Oudre & Vayatis 2020 is verified (Signal Processing 167:107299, DOI 10.1016/j.sigpro.2019.107299). Use it as the method origin only.
3. **BOCPD (decision 3):** Adams & MacKay 2007 is the origin. I found no peer-reviewed 2021+ use of BOCPD on facial or behavioral video. The closest verified items are Gundersen et al. 2021 (UAI; evaluated on "synthetic, video, and audio data") and Stival et al. 2023 (Annals of Applied Statistics; heart rate and speed from wearables during sports, a doubly-online changepoint method). I found no guidance on choosing a hazard value or a truncation cap of 50. The only verified statement is the textbook one: a geometric gap prior gives a constant hazard 1/lambda. State hazard 1/20, cap 50, the prior and the 3-component PCA as fixed choices that were not tuned.
4. **Learned attention selector (decision 4):** Ilse et al. 2018 (ICML) is the origin. Using the attention weights to pick frames is an extension of Ilse et al. The recent successors I verified are learned frame selectors for action recognition: SMART (AAAI 2021), FrameExit (CVPR 2021) and OCSampler (CVPR 2022, venue from the CVF URL only). For MIL on facial video, M3DFEL (CVPR 2023) uses MIL for dynamic facial expression recognition, but I could not open its page (HTTP 403) and checked it only through a search summary. I found no learned frame selection for engagement.
5. **SMOTE (decision 5):** I found no peer-reviewed 2021+ evidence that SMOTE helps neural pipelines. Elor & Averbuch-Elor 2022 is a PREPRINT (arXiv 2201.08528) and says balancing "does not improve prediction performance for the strong ones" (tabular data). van den Goorbergh et al. 2022 (JAMIA) is a peer-reviewed warning that SMOTE-type corrections do not raise AUC, but I could only confirm its venue and findings through search results (the PMC page was blocked). The manuscript's own statement ("SMOTE had no material effect") fits this literature. Say that SMOTE is used to give exactly equal class sizes in every condition, not because it is expected to improve accuracy.
6. **Statistics (decision 6):** Origins are all verified or already in the bib. Two additions come from Dror: Dror et al. 2018 (ACL, test-selection protocol) and Dror et al. 2019 (ACL, almost stochastic order). The 2021+ items are Bouthillier et al. 2021 (MLSys) on variance, Marie et al. 2021 (ACL) on how often significance testing is done in MT papers, and Ulmer et al. 2022 (an ICLR workshop poster, not a main-track paper). One caution: Fagerland et al. 2013 (BMC Med Res Methodol) reports that the exact conditional McNemar test is conservative and recommends the mid-p version. Because the thesis uses the exact test, state that it is conservative on purpose.
7. **Equivalence/TOST (decision 6):** I found no peer-reviewed 2021+ source on TOST in ML. The hits were arXiv preprints I could not trust (they carry implausible IDs), so I did not use them. Cite Lakens 2017 (origin) and say the 2-point margin is a pre-set choice with reasons (already written in §4.6).
8. **Five seeds (decision 7):** No source recommends five. Bouthillier et al. 2021 and Picard 2021 (PREPRINT) show that seed variance is real and should be reported. Colas et al. 2018 (arXiv, RL) says the number should come from a power analysis. Present five as a convention that was set before the results, and the "reliable only if significant in all five" rule as the safeguard.
9. **No tuning (decision 8):** I found no source that approves holding the model fixed to isolate an input factor. The sources I found argue the other way. Dodge et al. 2019 (arXiv preprint) says that "test-set performance scores alone are insufficient for drawing accurate conclusions about which model performs best". The thesis should say that the classifier comparison is between defaults and that this is a stated limit. The input factor is the only thing that varies, so the comparison between frame selection rules is fair at the same fixed model.
10. **Linear probing (decision 9):** Kumar et al. 2022 (ICLR) is verified. Radford et al. 2021 (ICML, PMLR 139) is verified as a record, but I could not read its linear-probe section. He et al. 2021 (MAE) is only an arXiv record in my check. No claim about a standard protocol was confirmed beyond those.

## 2. Sources table

| Key (suggested) | Authors | Year | Title | Venue | DOI or URL | Policy check | Supports |
|---|---|---|---|---|---|---|---|
| truong2020 (in bib) | Truong, Oudre, Vayatis | 2020 | Selective review of offline change point detection methods | Signal Processing 167, 107299 (journal) | 10.1016/j.sigpro.2019.107299 | Method origin (verified via Crossref) | window-sliding changepoint (D2) |
| adams2007 (in bib) | Adams, MacKay | 2007 | Bayesian Online Changepoint Detection | arXiv:0710.3742 (technical report; ar5iv and Princeton copies found in search, not opened) | https://arxiv.org/abs/0710.3742 | Method origin, not re-opened | BOCPD, constant hazard (D3) |
| gundersen2021 | Gundersen, Cai, Zhou, Engelhardt, Adams | 2021 | Active multi-fidelity Bayesian online changepoint detection | UAI 2021 (arXiv comments field: "37th Conference on Uncertainty in Artificial Intelligence") | https://arxiv.org/abs/2103.14224 | 2021+ top-venue-level; venue from the arXiv comments field only | BOCPD evaluated on video (D3) |
| stival2023 | Stival, Bernardi, Dellaportas | 2023 | Doubly-online changepoint detection for monitoring health status during sports activities | Annals of Applied Statistics (journal) | 10.1214/22-aoas1724 | 2021+ journal (verified via Crossref) | online changepoint on physiological/behavioral signals (D3) |
| altamirano2023 | Altamirano, Briol, Knoblauch | 2023 | Robust and Scalable Bayesian Online Changepoint Detection | arXiv:2302.04759 | https://arxiv.org/abs/2302.04759 | PREPRINT; peer-reviewed version not searched | robustness of BOCPD (D3, context only) |
| ilse2018 | Ilse, Tomczak, Welling | 2018 | Attention-based Deep Multiple Instance Learning | ICML 2018, PMLR 80:2127-2136 | https://proceedings.mlr.press/v80/ilse18a.html | Method origin (verified) | attention weights as instance contribution (D4) |
| gowda2021 | Gowda, Rohrbach, Sevilla-Lara | 2021 | SMART Frame Selection for Action Recognition | AAAI 2021 (vol. 35, issue 2, pp. 1451-1459, from search listing of the AAAI OJS page; the page itself was blocked; arXiv comments say "To be published in AAAI-21") | https://ojs.aaai.org/index.php/AAAI/article/view/16235 ; https://arxiv.org/abs/2012.10671 | 2021+ top venue | learned frame selection on short trimmed clips (D4) |
| ghodrati2021 | Ghodrati, Ehteshami Bejnordi, Habibian | 2021 | FrameExit: Conditional Early Exiting for Efficient Video Recognition | CVPR 2021 (oral; from arXiv comments) | https://arxiv.org/abs/2104.13400 | 2021+ top venue | learned frame budget (D4) |
| lin2022 | Lin, Duan, Chen, Lin, Wang | 2022 | OCSampler: Compressing Videos to One Clip with Single-step Sampling | CVPR 2022 (from the CVF open-access URL in search results; arXiv record lists no venue; PDF fetch got 403) | https://arxiv.org/abs/2201.04388 | 2021+ top venue, venue weakly confirmed | learned frame selection policy (D4) |
| wang2023m3dfel | Wang, Li et al. (full author list not verified) | 2023 | Rethinking the Learning Paradigm for Dynamic Facial Expression Recognition | CVPR 2023, pp. 17958-17968 (from search summary; CVF page returned 403) | https://openaccess.thecvf.com/content/CVPR2023/html/Wang_Rethinking_the_Learning_Paradigm_for_Dynamic_Facial_Expression_Recognition_CVPR_2023_paper.html | 2021+ top venue, not opened | MIL in facial video (D4) |
| elor2022 | Elor, Averbuch-Elor | 2022 | To SMOTE, or not to SMOTE? | arXiv:2201.08528 | https://arxiv.org/abs/2201.08528 | PREPRINT; searched, no venue found | SMOTE and balancing (D5) |
| goorbergh2022 | van den Goorbergh et al. (author list not verified) | 2022 | The harm of class imbalance corrections for risk prediction models: illustration and simulation using logistic regression | JAMIA 29(9):1525-1534 | 10.1093/jamia/ocac093 | 2021+ journal, found via search results only (PMC and Crossref fetches failed) | SMOTE does not improve discrimination (D5) |
| fagerland2013 | Fagerland, Lydersen, Laake | 2013 | The McNemar test for binary matched-pairs data: mid-p and asymptotic are better than exact conditional | BMC Med Res Methodol 13:91 | 10.1186/1471-2288-13-91 | Pre-2021 journal; included as a critique only; not opened | exact McNemar is conservative (D6) |
| dror2018 | Dror, Baumer, Shlomov, Reichart | 2018 | The Hitchhiker's Guide to Testing Statistical Significance in NLP | ACL 2018, pp. 1383-1392 | 10.18653/v1/P18-1128 | Pre-2021 top venue; guidance origin; seen in search listing, not opened | test selection protocol (D6) |
| dror2019 | Dror, Shlomov, Reichart | 2019 | Deep Dominance - How to Properly Compare Deep Neural Models | ACL 2019, pp. 2773-2785 | 10.18653/v1/P19-1266 | Method origin (verified at aclanthology.org/P19-1266) | almost stochastic order, distributions across seeds (D6, D7) |
| bouthillier2021 | Bouthillier et al. (17 authors) | 2021 | Accounting for Variance in Machine Learning Benchmarks | Proceedings of MLSys 3 (2021) | https://proceedings.mlsys.org/paper_files/paper/2021/hash/0184b0cd3cfb185989f858a1d9f5c1eb-Abstract.html | 2021+ top venue (verified) | variance sources (D6, D7, D8) |
| marie2021 | Marie, Fujita, Rubino | 2021 | Scientific Credibility of Machine Translation Research: A Meta-Evaluation of 769 Papers | ACL 2021 (2021.acl-long.566) | https://aclanthology.org/2021.acl-long.566 ; https://arxiv.org/abs/2106.15195 | 2021+ top venue; seen in search results only | testing practice (D6) |
| ulmer2022 | Ulmer, Hardmeier, Frellsen | 2022 | deep-significance: Easy and Meaningful Statistical Significance Testing in the Age of Neural Networks | ICLR 2022 workshop "Setting up ML Evaluation Standards to Accelerate Progress" (poster); arXiv:2204.06815 | https://www.iclr.cc/virtual/2022/7323 | 2021+ workshop poster; arXiv listing has no journal-ref | ASO implementation (D6) |
| picard2021 | Picard | 2021 (rev. 2023) | Torch.manual_seed(3407) is all you need: On the influence of random seeds in deep learning architectures for computer vision | arXiv:2109.08203 | https://arxiv.org/abs/2109.08203 | PREPRINT; peer-reviewed version not searched | seed variance (D7) |
| colas2018 | Colas, Sigaud, Oudeyer | 2018 | How Many Random Seeds? Statistical Power Analysis in Deep RL Experiments | arXiv:1806.08295 | https://arxiv.org/abs/1806.08295 | PREPRINT, pre-2021, RL only; abstract-level only | seed count by power analysis (D7) |
| dodge2019 | Dodge et al. | 2019 | Show Your Work: Improved Reporting of Experimental Results | arXiv:1909.03004 (the EMNLP 2019 venue was not confirmed on the record I opened) | https://arxiv.org/abs/1909.03004 | PREPRINT as opened; pre-2021 | tuning and comparison caveat (D8) |
| kumar2022 | Kumar, Raghunathan, Jones, Ma, Liang | 2022 | Fine-Tuning can Distort Pretrained Features and Underperform Out-of-Distribution | ICLR 2022 (oral) | https://iclr.cc/virtual/2022/poster/5945 ; https://arxiv.org/abs/2202.10054 | 2021+ top venue | linear probing vs fine-tuning (D9) |
| radford2021 | Radford et al. | 2021 | Learning Transferable Visual Models From Natural Language Supervision | ICML 2021, PMLR 139 | https://proceedings.mlr.press/v139/radford21a.html | 2021+ top venue (record verified) | frozen CLIP features; linear-probe section not read (D9) |
| he2021mae | He, Chen, Xie, Li, Dollar, Girshick | 2021 | Masked Autoencoders Are Scalable Vision Learners | arXiv:2111.06377 (CVPR 2022 version not confirmed in my check) | https://arxiv.org/abs/2111.06377 | PREPRINT as opened | linear probing as standard protocol (D9), weak |
| scipy-find-peaks | SciPy documentation | current | scipy.signal.find_peaks | software documentation | https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html | Tool documentation | `distance` semantics (D2) |
| mediapipe-doc | Google | current | Face landmark detection guide | software documentation | https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker | Tool documentation | internal input sizes (D1) |

## 3. Details per decision

### D1. Every second frame of 30 fps video, longer side 640 px

- **What I found:** No peer-reviewed source tests either value for landmark-based engagement or emotion. A search for frame-rate subsampling studies returned a general observation that consecutive frames change little, in an engagement paper whose identity I could not confirm, and no accuracy comparison. I did not use it.
- **MediaPipe documentation (not peer-reviewed):** The model bundle table lists "FaceDetector: 128 x 128 FaceLandmarker-V2: 256 x 256", and the Features section says "Processing includes image rotation, resizing, normalization, and color space conversion." So the models take a much smaller input than 640 px, and the 640 px cap only controls the size of the frame handed to the task (and the time taken). The page does not say how the resize is done.
- **Suggested justification:** "We read every second frame (15 fps) and cap the longer side at 640 px to halve the extraction time. These two values were fixed in advance for speed and were not tuned, and MediaPipe resizes its input to 256 x 256 internally."
- **Caution:** I did not find evidence that 15 fps loses nothing. Do not claim that it does.

### D2. Centering, velocity, 5-point smoothing, `distance`, top-k, window-sliding changepoint

- **Truong, Oudre & Vayatis 2020, Signal Processing 167:107299** (verified via Crossref). Method origin for the window-sliding family. No quote was read from the text, so the "equivalent to the simplest window-sliding configuration" statement in §4.4 should be checked against the paper by the author.
- **scipy `find_peaks`:** "Required minimal horizontal distance (>= 1) in samples between neighbouring peaks." and "Smaller peaks are removed first until the condition is fulfilled for all remaining peaks." This supports the description of the minimum separation in §4.4: when two peaks are closer than `distance`, the smaller one is dropped.
- **Centering, 5-point average, distance of 7, top-k:** I found no source that supports these values. State them as untuned engineering choices. For the five-point average, the reason given in the chapter (a single jittery frame should not create a peak) is the whole justification. For distance 7 scanned frames (14 video frames, about 0.47 s at 30 fps), the stated reason is to avoid selecting several frames of one continuous movement, and it equals $L$ for BOCPD so that both content rules use the same spacing.
- **Related selection precedent:** SMART (AAAI 2021) and OCSampler (CVPR 2022) support the broader idea that content-dependent frame selection can beat uniform sampling for action recognition, but they are learned selectors, not velocity-peak rules (see D4). I did not find a verified source for velocity-peak or keyframe selection by landmark motion in 2021+.
- **Suggested justification:** "The velocity signal, its five-point smoothing and the seven-frame peak spacing are fixed, untuned choices made before any result was seen. Each has one stated reason (remove whole-face shift, avoid single-frame jitter, avoid picking one movement twice), and the method is described as velocity-peak selection, not as a tuned changepoint detector."

### D3. BOCPD (hazard 1/20, NIG prior, cap 50, PCA to 3)

- **Adams & MacKay 2007** is the origin (arXiv:0710.3742; not re-opened by me; the search summary describes "H(tau) = 1/lambda" for the geometric case). The constant hazard 1/20 follows from a geometric prior on segment length with mean 20 scanned frames, as the chapter already says.
- **Gundersen et al. 2021 (UAI):** arXiv abstract: "We evaluate this framework on synthetic, video, and audio data." This is a 2021 top-venue-level extension of BOCPD with video in the evaluation, but it is about choosing a fidelity (cost) level, not about engagement or faces, so use it only to show BOCPD has been run on video.
- **Stival et al. 2023 (AOAS):** a doubly-online changepoint method for monitoring health status in sports; per the search summary it uses heart rate and speed from wearables (the Crossref record I opened confirms only title, journal, year, DOI). Use it as a journal example of online changepoint detection on behavioral or physiological signals.
- **Altamirano, Briol & Knoblauch 2023 (PREPRINT):** abstract says the method "provides provable robustness by leveraging the generalised Bayesian perspective." It addresses BOCPD's sensitivity to outliers and misspecification. A peer-reviewed version was not searched. It is context for the limit "BOCPD under a Gaussian model is sensitive to outliers".
- **Truncation:** The only truncation sources I found are not peer-reviewed or not opened (ICML 2010 paper by Saatci et al., a Rust library doc). I could not open the ICML 2010 PDF (404). Search summaries say pruning relies on the run-length distribution being highly peaked. No source gives a rule for a cap of 50. The chapter's own reason (2.5 times the mean segment) is the justification.
- **PCA to 3 components, NIG prior values ($\mu_0=0$, $\kappa_0=1$, $\alpha_0=2$, $\beta_0=1$), $L=7$:** no source found. State them as fixed, untuned, with the reasons in §4.4.
- **Gap:** I did not find any 2021+ peer-reviewed BOCPD application to facial or body video, or any guidance on picking the hazard. Say so in the limitations or the justification and do not imply support.
- **Suggested justification:** "BOCPD follows Adams and MacKay (2007) with a constant hazard of 1/20, which corresponds to segments of 20 scanned frames on average. The hazard, the prior, the cap of 50 and the three components were set before any result was seen, because we found no guidance for choosing them for facial video."

### D4. Attention MIL as a learned selector, top-k attention weights

- **Ilse et al. 2018 (ICML), PMLR 80:2127-2136:** the abstract says the attention-based pooling "provides insight into the contribution of each instance to the bag label." That supports reading attention weights as instance importance. It does not say the weights are faithful selectors, so describe the top-k step as the thesis's own use.
- **SMART (AAAI 2021):** arXiv abstract: "we propose a method that instead of selecting frames by considering one at a time, considers them jointly." It reports Kinetics, Something-something and UCF101 results with 4 to 10 times less computation (from the arXiv abstract). It targets short, trimmed videos, like the 10-second clips here.
- **FrameExit (CVPR 2021):** abstract: "we propose to use a simple sampling strategy combined with conditional early exiting to enable efficient recognition." Related: it learns how many frames to use, not which ones.
- **OCSampler (CVPR 2022, venue weakly confirmed):** abstract: "learning instance-specific video condensation policies to select informative frames."
- **M3DFEL (CVPR 2023, not opened by me):** per a search summary, it treats dynamic facial expression recognition as weakly supervised and uses multi-instance learning. This is the closest 2021+ top-venue use of MIL on facial video. I did not read the paper, so confirm before citing any detail.
- **AdaFrame and SCSampler:** AdaFrame (Wu et al.) was found only as an arXiv record in search (arXiv 1811.12432) with the venue not confirmed; do not cite it with CVPR 2019 until checked. `korbar2019` is already in the bib.
- **Engagement:** my searches found no frame selection by attention or MIL for engagement. Das et al. 2024 (already in bib as `das2024`, Applied Intelligence 2023 per search summary of the Springer link) classifies engagement per frame with transfer from another dataset; it does not select frames.
- **Suggested justification:** "The learned selector scores each frame with attention-based MIL (Ilse et al., 2018) and keeps the top k. This follows the idea of learned frame selection in video recognition (Gowda et al., 2021; Lin et al., 2022), applied here to a clip-level engagement label. We do not claim that attention weights explain the label."

### D5. SMOTE

- **Elor & Averbuch-Elor 2022 (PREPRINT, tabular data, 73 datasets per search summary):** "we find that balancing does not improve prediction performance for the strong ones." and "Our results support the known utility of balancing for weak classifiers." I searched for a peer-reviewed version and found none (the ar5iv template names CIKM 2022, but that is a template header, not proof of acceptance).
- **van den Goorbergh et al. 2022 (JAMIA):** per search results, random undersampling, random oversampling and SMOTE gave poorly calibrated models and no higher AUC than models without correction, on logistic regression for risk prediction. I could not open the full text.
- **Neural and image context (pre-2021):** Buda et al. 2018 (Neural Networks, found in search) is a systematic study of imbalance in CNNs; it did not evaluate SMOTE itself, so I do not recommend citing it for SMOTE.
- **Class-weighted loss:** search results mention a 2024 arXiv paper comparing SMOTE, class weights and threshold calibration (arXiv 2409.19751) and a 2024 preprint "Do we need rebalancing strategies?" (arXiv 2402.03819). Both are PREPRINTS I did not open, so I do not rely on them.
- **Near-balanced data:** I found no source on SMOTE on near-balanced data specifically. The chapter's own preliminary finding (no material effect) stands alone.
- **Suggested justification:** "SMOTE is used only to make the two classes exactly equal in every condition, as in the preliminary study. It is not expected to raise accuracy, and recent work finds that balancing does not help strong classifiers (Elor and Averbuch-Elor, 2022)."

### D6. Evaluation statistics

- **Origins (already in bib, not re-opened):** McNemar 1947, Dietterich 1998, Holm 1979, Efron 1993, Lakens 2017, Demsar 2006, Dror et al. 2017.
- **Fagerland et al. 2013 (journal; search summary, not opened):** the exact conditional test and the corrected asymptotic test "did not perform well for any of the considered scenarios", and the mid-p test did not violate the nominal level in any of the 9595 scenarios. The authors recommend mid-p or the asymptotic test. This is a published argument against the thesis's choice of the exact test. A fair sentence: the exact test never exceeds the nominal false-positive rate but is conservative, which suits a study making 254 comparisons. This is my suggestion, not a quotation from the paper.
- **Dror et al. 2018 (ACL):** proposes a practical protocol for choosing a significance test; found testing often ignored or misused in ACL and TACL 2017 papers (search summary). Not opened.
- **Dror, Shlomov & Reichart 2019 (ACL):** abstract (opened): "Proper DNN comparison hence requires a comparison between their empirical score distributions on unseen data." Proposes the almost-stochastic-dominance test for comparing deep models. This is the source for "almost stochastic order". The thesis compares per-seed predictions with McNemar instead, so say so and say why: McNemar works on paired clip-level outcomes.
- **Ulmer, Hardmeier & Frellsen 2022 (ICLR 2022 workshop poster):** arXiv abstract: "statistical significance testing (SST) is still not widely used". The package covers ASO, bootstrap and permutation tests (search summary).
- **Marie, Fujita & Rubino 2021 (ACL):** search summary: never more than 65.0% of publications in a year performed significance testing, and the use dropped sharply after 2016. Not opened.
- **Bouthillier et al. 2021 (MLSys):** abstract: "variance due to data sampling, parameter initialization and hyperparameter choice impact markedly the results." The page does not list the recommendations.
- **Paired bootstrap, Holm:** no 2021+ source found. Keep Efron 1993 and Holm 1979 as origins.
- **TOST:** Lakens 2017 is the origin. I found no peer-reviewed 2021+ use in ML (search hits were preprints with implausible arXiv IDs, which I excluded). State that the margin of 2 points is a pre-set choice with three stated reasons.
- **Suggested justification:** "Paired outcomes on the same clips are compared with the exact McNemar test (Dietterich, 1998), which never exceeds the nominal false-positive rate. It can be conservative (Fagerland et al., 2013), which is acceptable for 254 comparisons corrected with Holm (1979)."

### D7. Five seeds

- **Bouthillier et al. 2021:** variance from initialization is a real source of benchmark variation (see D6 quote).
- **Picard 2021 (PREPRINT):** abstract: "it is surprisingly easy to find an outlier that performs much better or much worse than the average." Search summaries say he trained 10,000 seeds on CIFAR-10 with a best-to-worst gap near 1.82 points; I did not read those numbers in the paper.
- **Colas et al. 2018 (PREPRINT, RL):** search summary says the seed count should come from a power analysis. A statement that earlier RL papers used five seeds or fewer was not verified in the primary text.
- **Number of seeds:** I found no source that recommends five. Do not cite one for the number.
- **Suggested justification:** "Five seeds is a fixed convention chosen for cost. Because single-seed results can differ by seed (Picard, 2021; Bouthillier et al., 2021), a difference is called reliable only if it holds in all five seeds. The preliminary study found a reversed direction in three of five seeds."

### D8. No hyperparameter tuning

- **No supporting source found.** The sources I found treat tuning as a confound the other way: comparisons depend on the tuning budget given to each arm.
- **Dodge et al. 2019 (arXiv, pre-2021):** "test-set performance scores alone are insufficient for drawing accurate conclusions about which model performs best". Search summaries also describe a related paper (Choi et al., arXiv 1910.05446) that shows comparisons are sensitive to the tuning protocol; I did not open it.
- **Google tuning playbook (web guide, not peer-reviewed):** a search summary says it recommends fixing a nuisance hyperparameter only when the caveats from fixing it are less costly than including it. I did not open it.
- **Honest framing:** the input factor (frame selection) is varied while the model is held fixed, so differences between selection rules are not caused by tuning. But a classifier ranking would be unfair, and the chapter already says so ("a comparison between default settings").
- **Suggested justification:** "No classifier is tuned, so that any difference between conditions comes from the selected frames. This follows from holding everything else fixed. It means the study cannot say which classifier is best when tuned."

### D9. Frozen features with a light classifier (linear probing)

- **Kumar et al. 2022 (ICLR, oral):** abstract-level (via search summary and arXiv): fine-tuning can underperform linear probing out-of-distribution when "pretrained features are strong and the distribution shift is large". It defines linear probing as training only the final layer on frozen features.
- **Radford et al. 2021 (ICML, PMLR 139):** record verified; the abstract does not mention a linear probe, so I could not verify a protocol statement from it.
- **He et al. 2021 (MAE, arXiv record):** venue not confirmed in my check; search summaries say it uses a linear probing protocol.
- **Suggested justification:** "The learned-feature arm uses frozen pretrained embeddings and a light classifier, a standard way to test how good the features are without retraining the backbone (Kumar et al., 2022)."

## 4. Suggested BibTeX (only from verified fields; unverified fields marked)

```bibtex
@inproceedings{ilse2018,
  author    = {Ilse, Maximilian and Tomczak, Jakub and Welling, Max},
  title     = {Attention-based Deep Multiple Instance Learning},
  booktitle = {Proceedings of the 35th International Conference on Machine Learning},
  series    = {Proceedings of Machine Learning Research},
  volume    = {80},
  pages     = {2127--2136},
  year      = {2018}
}
@inproceedings{gowda2021,
  author    = {Gowda, Shreyank N. and Rohrbach, Marcus and Sevilla-Lara, Laura},
  title     = {{SMART} Frame Selection for Action Recognition},
  booktitle = {Proceedings of the AAAI Conference on Artificial Intelligence},
  volume    = {35},
  number    = {2},
  pages     = {1451--1459},
  year      = {2021}
}
@inproceedings{ghodrati2021,
  author    = {Ghodrati, Amir and Ehteshami Bejnordi, Babak and Habibian, Amirhossein},
  title     = {{FrameExit}: Conditional Early Exiting for Efficient Video Recognition},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition},
  year      = {2021}
}
@inproceedings{lin2022ocsampler,
  author    = {Lin, Jintao and Duan, Haodong and Chen, Kai and Lin, Dahua and Wang, Limin},
  title     = {{OCSampler}: Compressing Videos to One Clip with Single-step Sampling},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition},
  year      = {2022},
  note      = {venue taken from the CVF open-access URL; pages not verified}
}
@inproceedings{gundersen2021,
  author    = {Gundersen, Gregory W. and Cai, Diana and Zhou, Chuteng and Engelhardt, Barbara E. and Adams, Ryan P.},
  title     = {Active Multi-fidelity {B}ayesian Online Changepoint Detection},
  booktitle = {Proceedings of the 37th Conference on Uncertainty in Artificial Intelligence},
  year      = {2021},
  note      = {venue from the arXiv comments field; pages and series not verified; arXiv:2103.14224}
}
@article{stival2023,
  author  = {Stival, Mattia and Bernardi, Mauro and Dellaportas, Petros},
  title   = {Doubly-online changepoint detection for monitoring health status during sports activities},
  journal = {The Annals of Applied Statistics},
  year    = {2023},
  doi     = {10.1214/22-aoas1724},
  note    = {volume, number and pages not verified; author first names not verified}
}
@inproceedings{bouthillier2021,
  author    = {Bouthillier, Xavier and others},
  title     = {Accounting for Variance in Machine Learning Benchmarks},
  booktitle = {Proceedings of Machine Learning and Systems},
  volume    = {3},
  year      = {2021}
}
@inproceedings{dror2019,
  author    = {Dror, Rotem and Shlomov, Segev and Reichart, Roi},
  title     = {Deep Dominance - How to Properly Compare Deep Neural Models},
  booktitle = {Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics},
  pages     = {2773--2785},
  year      = {2019},
  doi       = {10.18653/v1/P19-1266}
}
@inproceedings{dror2018,
  author    = {Dror, Rotem and Baumer, Gili and Shlomov, Segev and Reichart, Roi},
  title     = {The Hitchhiker's Guide to Testing Statistical Significance in Natural Language Processing},
  booktitle = {Proceedings of the 56th Annual Meeting of the Association for Computational Linguistics},
  pages     = {1383--1392},
  year      = {2018},
  doi       = {10.18653/v1/P18-1128}
}
@inproceedings{kumar2022,
  author    = {Kumar, Ananya and Raghunathan, Aditi and Jones, Robbie and Ma, Tengyu and Liang, Percy},
  title     = {Fine-Tuning can Distort Pretrained Features and Underperform Out-of-Distribution},
  booktitle = {International Conference on Learning Representations},
  year      = {2022}
}
@article{fagerland2013,
  author  = {Fagerland, Morten W. and Lydersen, Stian and Laake, Petter},
  title   = {The {McNemar} test for binary matched-pairs data: mid-p and asymptotic are better than exact conditional},
  journal = {BMC Medical Research Methodology},
  volume  = {13},
  pages   = {91},
  year    = {2013},
  doi     = {10.1186/1471-2288-13-91}
}
@article{goorbergh2022,
  author  = {van den Goorbergh, Ruben and others},
  title   = {The harm of class imbalance corrections for risk prediction models: illustration and simulation using logistic regression},
  journal = {Journal of the American Medical Informatics Association},
  volume  = {29},
  number  = {9},
  pages   = {1525--1534},
  year    = {2022},
  doi     = {10.1093/jamia/ocac093},
  note    = {authors, venue and pages from search results only}
}
@misc{elor2022,
  author = {Elor, Yotam and Averbuch-Elor, Hadar},
  title  = {To {SMOTE}, or not to {SMOTE}?},
  year   = {2022},
  eprint = {2201.08528},
  archivePrefix = {arXiv},
  note   = {PREPRINT}
}
@misc{picard2021,
  author = {Picard, David},
  title  = {Torch.manual\_seed(3407) is all you need: On the influence of random seeds in deep learning architectures for computer vision},
  year   = {2021},
  eprint = {2109.08203},
  archivePrefix = {arXiv},
  note   = {PREPRINT}
}
@inproceedings{ulmer2022,
  author    = {Ulmer, Dennis and Hardmeier, Christian and Frellsen, Jes},
  title     = {deep-significance: Easy and Meaningful Statistical Significance Testing in the Age of Neural Networks},
  booktitle = {ICLR 2022 Workshop on Setting up ML Evaluation Standards to Accelerate Progress},
  year      = {2022},
  note      = {poster; arXiv:2204.06815}
}
```

Already in the bib and verified this session: `truong2020` (Signal Processing 167, 107299, DOI 10.1016/j.sigpro.2019.107299, matches Crossref).

## 5. Could not confirm

- M3DFEL (Wang et al., CVPR 2023): CVF page returned 403. The MIL claim comes from a search summary and the author list is incomplete.
- OCSampler: the CVPR 2022 venue comes from the CVF open-access URL in search results; the arXiv record has no venue and the PDF returned 403.
- SMART and van den Goorbergh et al.: AAAI OJS page returned an access-denied page; PMC and Crossref returned errors. Metadata is from search results (and the SMART arXiv page).
- Adams & MacKay 2007, McNemar 1947, Dietterich 1998, Holm 1979, Lakens 2017, Chawla 2002, Demsar 2006, Dror 2017, Efron 1993: not re-opened. Only the existing bib entries cover them.
- Fagerland et al. 2013, Dror et al. 2018, Marie et al. 2021: metadata and findings from search results only.
- Truncation guidance for BOCPD: the ICML 2010 PDF returned 404. No source found for a cap of 50.
- Hazard selection guidance: none found. Wilson et al. 2010 and Agudelo-Espana et al. 2020 were not found or opened.
- AdaFrame venue (CVPR 2019): not confirmed; do not cite with a venue until checked.
- CLIP and MAE linear-probe sections: not read. MAE's CVPR 2022 venue not confirmed.
- Frame rate subsampling (15 fps) and resolution effects on landmark accuracy: no source found.
- The 30 to 6 fps engagement paper and an IEEE TAC adaptive-sampling paper appeared in search summaries. I could not open the two PDFs and did not identify them, so I excluded both.
- TOST in ML: only arXiv preprints, some with implausible future arXiv IDs; excluded.
- A peer-reviewed version of Elor & Averbuch-Elor, Picard, Altamirano et al.: searched once, nothing found for the first two; not searched for the third.

## 6. URLs read

- https://arxiv.org/abs/2103.03098 ; https://proceedings.mlsys.org/paper_files/paper/2021/hash/0184b0cd3cfb185989f858a1d9f5c1eb-Abstract.html
- https://arxiv.org/abs/2204.06815 ; https://www.iclr.cc/virtual/2022/7323
- https://arxiv.org/abs/2109.08203 ; https://arxiv.org/abs/2012.10671 ; https://arxiv.org/abs/2201.04388 ; https://arxiv.org/abs/2104.13400
- https://aclanthology.org/P19-1266/ ; https://proceedings.mlr.press/v80/ilse18a.html
- https://arxiv.org/abs/2201.08528 ; https://arxiv.org/abs/2103.14224 ; https://arxiv.org/abs/2302.04759
- https://arxiv.org/abs/2103.00020 ; https://proceedings.mlr.press/v139/radford21a.html ; https://arxiv.org/abs/2111.06377 ; https://arxiv.org/abs/1909.03004
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html ; https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker
- Crossref API records for Truong et al. 2020 and Stival et al. 2023
- Blocked or unreadable: AAAI OJS 16235, CVF OCSampler PDF, CVF M3DFEL pages, PMC9382395, Crossref (van den Goorbergh, Gundersen), icml.cc 2010 paper 170, two PDFs for the engagement frame-rate hits.
- Search results only: Fagerland et al. 2013, Dror et al. 2018, Marie et al. 2021, Kumar et al. 2022 (ICLR page), Colas et al. 2018, van den Goorbergh et al. 2022, Stival et al. 2023 summary.
