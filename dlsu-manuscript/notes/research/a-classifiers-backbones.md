# Topic A: classifiers, frame handling, and pretrained backbones in video-based engagement detection

Researched 2026-12-02. Scope: peer-reviewed, 2021 or later (journal or top venue) unless labeled. Frame-selection rules and landmark accuracy are not covered.

Conventions. "Verified" means I opened the paper text (PDF, arXiv, local PDF) or a Crossref record and read the quoted or cited item. "Metadata only" means Crossref or a publisher page confirmed title, venue, and year, but I did not read the method text. "Snippet" means I only saw a search-result summary; those are flagged and should not be cited for numbers without opening the source.

---

## 1. Summary

1. **Dominant family: sequence or spatiotemporal neural models on dense frame sequences.** Across the surveyed 2021+ papers the main model is LSTM/Bi-LSTM, TCN, Transformer, ST-GCN, or CNN+RNN, fed all frames or dense chunk sequences (about 60 frames up to about 300 frames, or 10 to 20 chunk tokens, each a statistic over many frames). I found no 2021+ peer-reviewed engagement paper that feeds only 3 to 7 frames to a sequence model.
2. **Few-frame inputs are rare, and none uses an LSTM.** Zhou et al. 2022 (SmartWorld) average about 3 key frames per DAiSEE clip, classified by a CNN or a linear SVM. Almotairi & Rawat 2026 (ICNC) select the top 8 of 16 uniformly sampled frames, pool them with attention weights plus a delta term, and classify with an MLP. Both are small-scale or low-tier evidence (see caveats in section 3).
3. **Classical ML is mostly a baseline or a probe, with a few exceptions.** In EngageNet (Singh 2023), CMOSE (Wu 2024), Abedi & Khan (2023, 2024), Copur 2022, Selim 2022, and Buono 2023 the main models are neural. Classical models are main models in: Abedi et al. "Bag of States" 2024 (SVM-RBF on codeword histograms; functional features plus SVM or RF reported only as comparison rows), Zhou 2022 (linear SVM beside a CNN), the Malekshahi 2024 preprint (KNN best of KNN/XGB/MLP/SVM/LR), and Savchenko 2021 (frozen EfficientNet features plus LinearSVC or Random Forest, on emotion, not engagement).
4. **Same-feature comparisons of classical versus neural heads are few, and they do not favor neural heads by default.** Bag of States (Multimedia Systems 2024) reports on DAiSEE: functional features plus SVM 55.75% and plus RF 59.09%, against BoS 66.58%; on IIITB data a non-sequential bag-of-words model beat a TCN on the same features. Malekshahi (preprint, balanced DAiSEE subset): KNN 67.64%, XGB 63.73%, MLP 62.73%, SVM 61.82%, LR 60.91%. No paper I found runs SVM, RF, MLP, and LSTM side by side on frozen per-frame embeddings for engagement.
5. **Sequence models versus pooling at small k: no engagement evidence directly at k = 3 to 7.** Indirect evidence: (a) Bag of States argues order is unnecessary and its order-free model matched or beat TCN; (b) CLIP4Clip (Neurocomputing 2022) found that parameter-free mean pooling of CLIP frame features was best on small datasets and sequence layers helped only with more data; (c) ViBED-Net (preprint) found LSTM 73.43% versus Transformer 62.39% on the same cached 60-frame features, so the choice among sequence models matters more than the sequence/no-sequence line; (d) Singh 2023 and CMOSE found TCN at or above Bi-LSTM and Transformer on chunk sequences. These support the claim "extra temporal parameters do not reliably pay off on small data", not "LSTM is redundant at k = 3".
6. **Backbone facts for the frozen arm.** DINOv2: Apache-2.0 code and models, embedding 384/768/1024/1536 (ViT-S/B/L/g), published in TMLR 2024, evaluated by linear probing on frozen features. CLIP: MIT license (GitHub), ICML 2021, linear-probe protocol. MARLIN (CVPR 2023): a video encoder that takes 16-frame clips at 224x224, ViT-S/B/L = 384/768/1024, code under CC BY-NC 4.0, weights license not stated. HSEmotion/EmotiEffNet: EfficientNet-B0 with 1280-d penultimate features, VGGFace2 pretraining then AffectNet fine-tuning, code Apache-2.0. ImageNet CNN weights (torchvision): the docs say weights "may have their own licenses or terms".
7. **Almotairi & Rawat 2026 (ICNC)** used DINOv2 (768-d embedding, 224x224 input, variant not named), compared MobileNetV2, ResNet101, InceptionV3, EfficientNet, VGG19, ViT and DINOv2 as backbones, and used an MLP head. Their EngageNet experiment uses only 70 training and 20 validation videos, so the numbers are not comparable to the official splits. **Singh et al. 2023 (EngageNet)** used OpenFace gaze, head pose, and AUs, plus MARLIN ViT-L (1024-d) features; no ImageNet CNN or DINOv2/CLIP baseline.
8. **Frozen embedding plus a light head is an accepted protocol.** DINOv2, CLIP, and MARLIN all report linear probing on frozen features as a standard evaluation. In affect work, Savchenko (SISY 2021) fed frozen AffectNet-fine-tuned EfficientNet descriptors, pooled by mean/max/min/std, to LinearSVC or Random Forest; Churaev & Savchenko 2024 state "the feature extraction DNNs are not fine-tuned" and train only a small attention classifier. DINOv2 itself notes linear probing is chosen "for simplicity, ensuring a reproducible evaluation", so SVM-RBF and MLP heads are a mild extension, not a violation.
9. **Caution on MARLIN as a "per-frame" backbone.** It consumes a 16-frame clip. Feeding it k = 3 to 7 non-contiguous frames is not its training regime (my inference from the input shape in its README). It fits the frozen arm only if clips are built around selected frames, or it is treated as a separate video-clip baseline.
10. **Implication for the classifier set (my reading, not a source claim).** The literature supports a conscious defense of {SVM-RBF, RF, MLP} as three different inductive biases on pooled features, and dropping LSTM at k <= 7 on the ground that a recurrent model over 3 to 7 non-contiguous steps has little order information to use and no precedent. The panel's "MLP and LSTM redundant?" worry is best answered with Bag of States and CLIP4Clip as the cited rationale, plus a limitation statement that no engagement paper tests sequence models at k <= 7.

---

## 2. Sources table

Policy check key: A = 2021+ journal; B = 2021+ top venue or main workshop; C = 2021+ other peer-reviewed conference or workshop proceedings; D = PREPRINT (no peer-reviewed version found in my searches unless stated); E = method origin or older; M = metadata only; V = method text read.

| Key | Authors | Year | Title | Venue | DOI / URL | Policy | Level | Supports |
|---|---|---|---|---|---|---|---|---|
| savchenko2022 | Savchenko, Savchenko, Makarov | 2022 | Classifying emotions and engagement in online learning based on a single facial expression recognition neural network | IEEE Trans. Affective Computing 13(4):2132-2143 | 10.1109/TAFFC.2022.3188390 | A | M (abstract only) | AffectNet-fine-tuned EfficientNet per-frame features for engagement; classifier unconfirmed |
| abedi2023affect | Abedi, Khan | 2023 | Affect-driven ordinal engagement measurement from video | Multimedia Tools and Applications 83(8) | 10.1007/s11042-023-16345-2 | A | V (arXiv v2 text) + Crossref | LSTM/TCN on frame-level affect + behavior; RF only for importance; EmoFAN features |
| buono2023 | Buono, De Carolis, D'Errico, Macchiarulo, Palestra | 2023 (online 2022) | Assessing student engagement from facial behavior in on-line learning | Multimedia Tools and Applications 82(9) | 10.1007/s11042-022-14048-8 | A | M (Crossref abstract) | LSTM on AUs, gaze, head pose, trained on EmotiW 2019 |
| selim2022 | Selim, Elkabani, Abdou | 2022 | Students engagement level detection in online e-learning using hybrid EfficientNetB7 together with TCN, LSTM, and Bi-LSTM | IEEE Access 10:99573-99583 | 10.1109/ACCESS.2022.3206779 | A | M + snippet results | End-to-end CNN+RNN/TCN |
| mehta2022 | Mehta, Prasad, Saurav, Saini, Singh | 2022 | Three-dimensional DenseNet self-attention neural network for automatic detection of student's engagement | Applied Intelligence 52 | 10.1007/s10489-022-03200-4 | A | M + snippet | End-to-end 3D CNN with self-attention |
| liao2021 | Liao, Liang, Pan | 2021 | Deep facial spatiotemporal network for engagement prediction in online learning | Applied Intelligence 51(10):6609-6621 | 10.1007/s10489-020-02139-8 | A | M + snippet | SE-ResNet-50 plus LSTM with global attention |
| abedi2024stgcn | Abedi, Khan | 2024 | Engagement measurement based on facial landmarks and spatial-temporal graph convolutional networks | ICPR 2024, Springer LNCS, pp. 321-338 (venue per existing .bib; arXiv v2 text read) | 10.1007/978-3-031-78201-5_21 (from .bib); arXiv 2403.17175 | B | V (arXiv) | ST-GCN on MediaPipe landmarks; compares end-to-end vs feature-based |
| vedernikov2024 | Vedernikov, Kumar, Chen, Seppanen, Li | 2024 | TCCT-Net | CVPRW 2024 (Crossref container: "2024 IEEE/CVF CVPRW") | 10.1109/CVPRW63382.2024.00475 | B | V (arXiv) + Crossref | Two-stream conv-transformer on head-pose signals |
| singh2023 | Singh, Hoque, Zeng, Wang, Ikeda, Dhall | 2023 | Do I have your attention: a large scale engagement prediction dataset and baselines | ICMI 2023 | 10.1145/3577190.3614164 | B | V (arXiv PDF) | EngageNet baselines: LSTM, CNN-LSTM, TCN, Transformer; MARLIN |
| wu2024cmose | Wu et al. | 2024 | CMOSE | CVPRW 2024 | 10.1109/cvprw63382.2024.00466 | B | V (arXiv) + Crossref | TCN vs Transformer vs Bi-LSTM on chunked features |
| copur2022 | Copur, Nakip, Scardapane, Slowack | 2022 | Engagement detection with multi-task training in e-learning environments | ICIAP 2022, LNCS | 10.1007/978-3-031-06433-3_35 | C | V (arXiv) + Crossref | OpenFace + windowed stats + Bi-LSTM; EngageWild data |
| abedi2024bag | Abedi, Thomas, Jayagopi, Khan | 2024 | Bag of states: a non-sequential approach to video-based engagement measurement | Multimedia Systems 30(1) | 10.1007/s00530-023-01244-1 | A | V (arXiv) + Crossref | Non-sequential bag-of-words; SVM-RBF best head; functional+SVM/RF baselines |
| das2024 | Das, Dev | 2024 | Enhancing frame-level student engagement classification through knowledge transfer techniques | Applied Intelligence 54(2) | 10.1007/s10489-023-05256-2 | A | M + snippet | Frame-level (single-image) classification, transfer learning |
| churaev2024 | Churaev, Savchenko | 2024 | To kill a student's disengagement: personalized engagement detection in facial video | AIED 2024 Workshops, CCIS 2150, pp. 329-337 | 10.1007/978-3-031-64315-6_29 | C | V (PDF) | Frozen EmotiEffNet features + frame-attention classifier |
| almotairi2026 | Almotairi, Rawat | 2026 | Multi-feature-fusion framework for robust learner engagement recognition in virtual environments | ICNC 2026 | 10.1109/ICNC68183.2026.11416935 | C | V (local PDF) | DINOv2 + head pose, top-8 of 16 frames, MLP |
| zhou2022 | Zhou, Pu, Yang | 2022 | Engagement detection of online learners based on key frames | IEEE SmartWorld/UIC/ScalCom/... 2022 | 10.1109/SmartWorld-UIC-ATC-ScalCom-DigitalTwin-PriComp-Metaverse56740.2022.00157 | C | V (local PDF) | About 3 key frames per clip; CNN and linear SVM |
| malekshahi2024 | Malekshahi, Kheyridoost, Fatemi | 2024 | A general model for detecting learner engagement: implementation and evaluation | arXiv 2405.04251 | arXiv:2405.04251 | D | V; peer-reviewed version not searched for | KNN/XGB/MLP/SVM/LR on same features |
| gothwal2025 | Gothwal, Banerjee, Biswas | 2025 | ViBED-Net | arXiv 2510.18016 | arXiv:2510.18016 | D | V; peer-reviewed version not searched for | Cached EfficientNetV2 features: LSTM vs Transformer |
| savchenko2021sisy | Savchenko | 2021 | Facial expression and attributes recognition based on multi-task learning of lightweight neural networks | IEEE SISY 2021 | 10.1109/sisy52375.2021.9582508 | C | V (arXiv v3) + Crossref | Frozen EfficientNet-B0 features; mean/max/min/std pooling; LinearSVC / RF |
| oquab2024dinov2 | Oquab et al. | 2024 | DINOv2: learning robust visual features without supervision | Transactions on Machine Learning Research (01/2024) | OpenReview a68SUt6zFt; arXiv 2304.07193 | A (TMLR is a journal; I did not check a ranking) | V | Frozen features, linear probe, license, embedding sizes |
| radford2021clip | Radford et al. | 2021 | Learning transferable visual models from natural language supervision | ICML 2021, PMLR 139:8748-8763 | proceedings.mlr.press/v139/radford21a.html | B | V (arXiv text) + PMLR page | Linear-probe protocol; CLIP |
| cai2023marlin | Cai et al. | 2023 | MARLIN | CVPR 2023 | 10.1109/CVPR52729.2023.00150 | B | V (arXiv) | 16-frame video encoder; linear probing and fine-tuning |
| luo2022clip4clip | Luo, Ji, Zhong, Chen, Lei, Duan, Li | 2022 | CLIP4Clip: an empirical study of CLIP for end to end video clip retrieval and captioning | Neurocomputing 508 | 10.1016/j.neucom.2022.07.028 | A | V (arXiv) + Crossref | Mean pooling vs LSTM vs Transformer over CLIP frame features |
| buch2022atp | Buch et al. | 2022 | Revisiting the "video" in video-language understanding | CVPR 2022 (Oral) (per arXiv comment) | arXiv 2206.01720 | B | abstract only | Single-frame (atemporal) probe is strong on many benchmarks |
| lei2021clipbert | Lei et al. | 2021 | Less is more: ClipBERT for video-and-language learning via sparse sampling | CVPR 2021 (venue from my knowledge, not verified in this session) | arXiv 2102.06183 | B (unverified venue) | abstract only | Sparse sampling matches full-video methods |

---

## 3. Details per source

### 3.1 Engagement-detection survey (Q1 and Q2)

Frame handling and classifier columns are as read in the source. "Role of classical ML" is main, baseline, probe, or none.

| Paper | Data | Features | How frames reach the model | Classifier(s) | Classical ML role | Venue, year |
|---|---|---|---|---|---|---|
| Savchenko et al. | EmotiW engagement data (per abstract) | Per-frame emotion features from one EfficientNet pretrained on face ID and fine-tuned on AffectNet | Face sequences per student; features "in each frame" (number not stated in what I read) | Not confirmed (see Could not confirm) | Unknown | IEEE TAC 2022 |
| Abedi & Khan (MTAP) | DAiSEE, EmotiW-EW (EngageWild) | Valence/arousal and latent embedding from pretrained EmoFAN (AffectNet), OpenFace eye/head, MediaPipe hands | DAiSEE: consecutive frames (the paper shows "5 (of 300) frames"); EW: 10-s clips with 50% overlap, 49-element clip-level statistics, fed as a sequence of clips | 2-layer LSTM; TCN; ordinal variants | Random Forest only to rank feature importance | MTAP 2023 |
| Buono et al. | Trained on EmotiW 2019; tested on 30-student own data per search summary | AUs, gaze, head pose | Not read | LSTM | None | MTAP 2023 |
| Selim et al. | DAiSEE and own VRESEE | EfficientNetB7 | Not confirmed | EfficientNetB7 + TCN / LSTM / Bi-LSTM; snippet: 64.67 / 67.48 / 66.39% on DAiSEE | None | IEEE Access 2022 |
| Mehta et al. | DAiSEE, EmotiW-EP | 3D DenseNet (end-to-end) | Not confirmed | 3D DenseNet with spatial/temporal/spatio-temporal self-attention | None | Appl. Intell. 2022 |
| Liao et al. | DAiSEE, EmotiW-EP | SE-ResNet-50 | Not confirmed | LSTM with global attention | None | Appl. Intell. 2021 |
| Abedi & Khan (ST-GCN) | EngageNet, DAiSEE | 468 MediaPipe 3D landmarks | T consecutive frames as a spatiotemporal graph | ST-GCN (3 layers, temporal kernel 9), ordinal variant | None | ICPR 2024 |
| Vedernikov et al. (TCCT-Net) | EngageNet | Per-frame head-pose rotations (two signals) | All frames; 30 fps (downsampled if higher) | Conformer-style stream plus CWT-tensor CNN stream | None | CVPRW 2024 |
| Singh et al. (EngageNet) | EngageNet; EngageWild for transfer | OpenFace gaze/head pose/AUs (16/12/70 dims after mean and std); MARLIN ViT-L 1024-d | Windows over a subsampled video; per-segment mean and std; LSTM-family uses 10 segments, Transformer uses 20 tokens | LSTM, CNN-LSTM, TCN, Transformer, Transformer+MLP fusion | None among baselines (related work mentions SVM/LR/RF from earlier papers) | ICMI 2023 |
| Wu et al. (CMOSE) | CMOSE | OpenFace, I3D | T chunks per video (min/max/variance per chunk); short videos repeated to over 250 frames | TCN (chosen), Transformer, Bi-LSTM | None | CVPRW 2024 |
| Copur et al. | EngageWild (149 training samples) | 29 OpenFace gaze/head/AU features | Windows of z frames; statistics per window (5 x n features); a = 100 aggregated frames fixed | 2-layer Bi-LSTM with triplet plus MSE loss | None | ICIAP 2022 |
| Abedi et al. (Bag of States) | IIITB Online SE, DAiSEE | Affect, eye/head, hand features | Videos split into equal segments (200 frames each, 12 segments for 2400-frame videos); codebook histograms | LR, RF, SVM (linear and RBF), FCNN tried; SVM-RBF best (gamma 0.01, C = 1); TCN as sequential comparison | Main (non-sequential model); functional-feature SVM/RF are comparison rows | Multimedia Systems 2024 |
| Das & Dev | DAiSEE (frame-level), WACV image dataset for pretraining | CNN | Single frames | CNN with transfer learning | None | Appl. Intell. 2024 |
| Churaev & Savchenko | EngageWild, DAiSEE (training); own 5-person test set | Frozen EmotiMobileNet or EmotiEffNet frame embeddings plus std statistic | N > 1 frames per video, face-cropped | Single-attention or self-attention frame classifier | None | AIED-W 2024 |
| Almotairi & Rawat | EngageNet and DAiSEE, binary Engaged vs Not; 70 train / 20 val videos | DINOv2 768-d plus yaw/pitch/roll | 16 uniformly sampled frames, then top-8 by attention-and-pose score | Attention-weighted pooling plus weighted deltas, then MLP | None | ICNC 2026 |
| Zhou et al. | DAiSEE, binary | LDP histograms for key-frame choice; 48x48 faces | Key frames chosen by expression similarity; "On average, 3 Key Frames are selected for each video" | CNN or linear SVM per key frame, statistical aggregation | Co-main (SVM 0.7384 vs CNN 0.7848 accuracy) | SmartWorld 2022 |
| Malekshahi et al. (preprint) | DAiSEE, balanced binary subset | 7-d emotion vector per frame from an FER-2013 CNN | Every z-th frame, up to m <= 300 frames | KNN, XGB, MLP, SVM, LR | Main | arXiv 2024 |
| Gothwal et al. (preprint) | DAiSEE | EfficientNetV2 penultimate features, 1028-d per frame, face and full frame, cached | 60 frames per video | LSTM or Transformer encoder, then MLP | None | arXiv 2025 |

Supporting quotes and locations.

- **Singh 2023.** "The tokens were created by dividing the 10 seconds video samples into 20 segments of uniform duration." Also "Empirically, we observed 10 cells (segments) as optimum setting." MARLIN: "We extracted 1024 dimension features by training ViT-large [8] encoders on YTF [23] dataset." Results sentence: MARLIN with the Transformer "achieved 65.2% on the Test set"; the fusion model row in Table 5 shows 66.5 (test) for G+HP+AU+MARLIN. Sec. 4.2.
- **CMOSE.** Table 4 (accuracy / average accuracy): Transformer 75.99 / 54.07; Bi-LSTM 75.74 / 56.73; TCN 77.48 / 60.94. "TCN outperforms other intricate modules like Transformer or Bi-LSTM." Sec. 5.3.1.
- **Abedi & Khan MTAP.** Sec. 5.2: "The videos are divided into 10-second clips with 50% overlap." Sec. 5.3: "Figure 4 shows the importance of affect and behavioral features using a random forest classifier." EmoFAN: "extracted face regions of size 256 x 256 are fed to the pretrained EmoFAN [32] on AffectNet".
- **Bag of States.** Sec. 2: functional features "are then fed to a non-sequential model, such as ... SVM, KNN, LR, or RF." Sec. 5.3.2: "the best results were obtained by the SVM with RBF kernel having kernel function of 0.01 and regularization parameter of 1." Sec. 5.3.1: BoW vs TCN "significant difference ... in all the three feature sets", "a non-sequential model ignoring the order ... is superior to a sequential model". Sec. 5.3.3 / Table 7: functional features + SVM 55.75, + RF 59.09; BoS 66.58 (best BoS row). Authors' own note: "The results of methods based on functionals are significantly lower than those of sequential and BoS models." Caution: that comparison uses whole-video functionals, not a few selected frames.
- **ST-GCN.** Sec. 4.3, Table 1 (EngageNet validation, 4-class): ResNet+TCN 0.5472; EfficientNet+LSTM 0.5757; EfficientNet+Bi-LSTM 0.5894; Singh feature-based best about 0.69; TCCT-Net 0.6891 (head pose only); ST-GCN 0.6937; ordinal ST-GCN 0.7124. Authors' reading: end-to-end "performance is inferior to that of feature-based methods."
- **Copur.** "The proposed system first extracts features with OpenFace, then aggregates frames in a window for calculating feature statistics ... Bi-LSTM". Dataset section: EngageWild, 149 training samples for the timing statement ("38 minutes for 149 samples"). Note: an earlier search summary claimed DAiSEE; the paper text shows EngageWild.
- **Almotairi & Rawat.** Sec. IV-B: "From each video, 16 frames were uniformly sampled, and the DoVx framework further refined these by selecting the top-8"; "we used 70 training videos and 20 validation videos". Sec. III-A: "The embedding h_t in R^768". Sec. III-C: "fed into a lightweight multilayer perceptron (MLP) classifier". Table I (EmotiW2023, accuracy): MobileNetV2 0.53, ResNet101 0.53, InceptionV3 0.63, EfficientNet 0.62, VGG19 0.62, ViT 0.66, DINOv2 0.75; proposed 0.88 (Table II). Table III compares the 88% with Singh's 65.6% (OpenFace+TCN), which is a 4-class result on the official split, while their task is binary on 90 videos. Whether DINOv2 is frozen or fine-tuned is not stated in the text I read.
- **Zhou 2022.** Sec. IV-B: "On average, 3 Key Frames are selected for each video". Table I: SVM 0.7384 / F1 0.8420, CNN 0.7848 / 0.8595. Table II (randomly selected face, repeated 10 times): SVM 0.6805, CNN 0.7301. Label scheme: DAiSEE collapsed to engaged/disengaged.
- **Malekshahi (preprint).** "every 'z'th frame is selected instead of all"; Table 5: KNN 67.64%, XGB 63.73%, MLP 62.73%, SVM 61.82%, LR 60.91% ("balanced data", 'Engagement' state); "both with KNN on balanced data" for the best two results. Features: "A seven-dimensional emotion vector is extracted from each frame". Note: a balanced evaluation subset on a few hundred videos, so differences of a few points are within noise (my comment).
- **ViBED-Net (preprint).** "With 60 frames per video, this produces a final feature sequence of shape (60, 1028)"; "precompute and cache the spatial features"; LSTM variant 73.43%; Transformer variant 62.39% and "completely fails to identify any 'Very Low' instances".
- **Churaev & Savchenko.** "It is important to emphasize that the feature extraction DNNs are not fine-tuned". "This paper used the standard deviation (std) that shows the best quality for engagement prediction [12]" where [12] is Savchenko et al. TAC 2022. This is the only evidence I could read about the TAC paper's feature aggregation, and it is second-hand.
- **Savchenko 2021 (SISY).** "The video descriptor ... with dimensionality 4D, e.g., 4 x 1280 = 5120 for EfficientNet-B0, is computed as a concatenation of statistical functions (mean, max, min and standard deviation)". "The videos were classified with either LinearSVC or Random Forests with 1000 trees trained on the L2-normed video descriptors." Table 7 (UTKFace ethnicity) compares Random Forest, SVM RBF, LinearSVC, and a new FC layer on frozen embeddings. Closing remark: "only traditional classifiers ... have been used in this paper".
- **Buono 2023.** Crossref abstract: LSTM predicts engagement "from facial action units, gaze, and head pose, trained on the EmotiW 2019 dataset", and its predictions were only weakly correlated with self-report in a class experiment. I did not read the method text (PMC page blocked by a browser check).

Older origin papers cited by these sources, not re-verified here: Kaur et al. 2018 (segment-based Random Forest and LSTM baselines, per Singh 2023 related work), Whitehill et al. 2014 (already in the .bib).

### 3.2 Pattern summary (Q2)

- Neural sequence models dominate: LSTM or Bi-LSTM (Abedi MTAP, Buono, Copur, Selim, Liao, ViBED), TCN (Singh, CMOSE, Abedi, Selim), Transformer (Singh, CMOSE, ViBED, TCCT-Net), GCN (ST-GCN), end-to-end 3D CNN (Mehta).
- Feature-based beats end-to-end on EngageNet in the ST-GCN paper's Table 1, but that table mixes sources and splits.
- Frame counts: from 3 (Zhou), 8 (Almotairi) and 10 to 20 chunk tokens (Singh), to 60 (ViBED) and 250 to 300 (CMOSE, Malekshahi, TCCT-Net, Abedi).
- Pooling or statistics before a non-sequential model exist as the "functional" family (mean and std per window or clip) and as the pooled-embedding family in Savchenko's work. They are used as baselines in the neural papers and as main models in Bag of States, Malekshahi, Savchenko SISY, and Zhou.
- Same-feature classical-versus-neural: Bag of States (SVM-RBF best of LR/RF/SVM/FCNN on codeword histograms; order-free beats TCN), Malekshahi (KNN > XGB > MLP > SVM > LR). Both are on DAiSEE or similar, with small sample or a balanced subset (Malekshahi) and whole-video context (BoS).

### 3.3 Sequence models with few frames (Q3)

- **CLIP4Clip (Neurocomputing 2022).** Insight 3 in the paper: "it is better not to introduce new parameters and adopt a mean pooling mechanism on video frames for small datasets ... introduce more parameters, e.g., the self-attention layer, ... for large datasets." Results text: "We think that it is hard to learn extra parameters beyond the pre-trained parameters given a small dataset." Frame-count study: "a significant increase between 1 and 6 frames", and 12 frames were used. Task is text-video retrieval, not engagement. It supports mean pooling of frozen or lightly tuned CLIP frame features as a competitive default with few frames and limited data.
- **Bag of States (2024).** Order-free codeword histograms matched or beat TCN on the same features (sections above). Domain-matched evidence, but it is segment-level, not k-frame-level.
- **ViBED-Net (preprint).** Transformer far below LSTM on identical cached features (62.39 vs 73.43), and the Transformer fails on minority classes. Shows that head choice changes minority-class behavior; relevant because class 0/"Not engaged" is a minority.
- **Singh 2023 and CMOSE.** TCN >= Transformer and Bi-LSTM on 10 to 20 chunk tokens. Attention-heavy models are not uniformly better on small chunk counts.
- **Image-level baselines in video-language work.** ATP (CVPR 2022) abstract: many benchmarks "don't require temporal reasoning"; ClipBERT (CVPR 2021) abstract: sparse sampling "matches or beats" full-video methods. Abstract-only reading; they show that few frames can suffice, not that sequence models fail on them.
- **Gap.** I found no paper that compares LSTM (or TCN/Transformer) against mean/std pooling of the same few frame features (k = 3 to 7) for engagement or facial affect. Savchenko's ICML 2023 adaptive-frame-rate paper and the EmotiW work (via the HSE library page) concern emotion recognition with fewer frames, but I did not read them.

### 3.4 Pretrained backbones for frozen features (Q4)

| Candidate | Weights and license | Input size | Embedding size | Reported frozen-feature use | Source |
|---|---|---|---|---|---|
| (a) ImageNet CNNs (ResNet, EfficientNet, VGG, Inception, MobileNetV2) | torchvision docs: weights "may have their own licenses or terms and conditions derived from the dataset used for training" and "It is your responsibility to determine whether you have permission to use the models for your use case." No specific license named | Not verified in this session (architecture-dependent) | Not verified in this session | Almotairi & Rawat 2026 Table I: MobileNetV2 0.53, ResNet101 0.53, InceptionV3 0.63, EfficientNet 0.62, VGG19 0.62 (EmotiW2023, 90-video subsets; fine-tuning status not stated). ResNet-50+TCN and EfficientNetB7+LSTM/TCN are used end-to-end elsewhere (Abedi CRV 2021, Selim 2022). | docs.pytorch.org/vision/stable/models.html; Almotairi Table I |
| (b) HSEmotion / EmotiEffNet (EfficientNet-B0/B2, MobileNet; VGGFace2 pretrain then AffectNet fine-tune) | Code Apache-2.0: "There is no limitation for both academic and commercial usage." A separate weights license is not stated on the page I read | Not confirmed (see Could not confirm) | B0: 1280-d penultimate features ("4 x 1280 = 5120 for EfficientNet-B0" after 4 statistics) | Frozen features plus mean/max/min/std pooling and LinearSVC or RF (SISY 2021); frozen features plus frame-attention (Churaev 2024); Table 1 in Churaev 2024 reports EmotiEffNet single/self-attention UAR 0.38/0.41 on DAiSEE 4-class | savchenko2021sisy; churaev2024; GitHub README (HSE-asavchenko, sb-ai-lab) |
| (b2) EmoFAN (AffectNet-pretrained) | Not checked | 256x256 face crops | Latent 32-d after a trained FC reduction; valence/arousal | Used as a feature extractor for engagement by Abedi & Khan (2023) and Bag of States (2024) | abedi2023affect |
| (c1) DINOv2 | Code and pretrained models under Apache 2.0 (paper text) | Pretraining crops at 224 and 98 (global/local); the paper evaluates at 224 and higher resolutions | ViT-S/14 384, ViT-B/14 768, ViT-L/14 1024, ViT-g/14 1536 (Table 17) | No frozen result for engagement from a peer-reviewed source other than Almotairi & Rawat 2026 (variant unnamed, 768-d). Table 7 in DINOv2 reports frozen linear probes on image and video classification. | oquab2024dinov2 |
| (c2) CLIP | MIT license (GitHub page) | ViT models trained on 224x224 (ViT-B/32, B/16, L/14) per Radford appendix | Not read from the paper text; not stated on GitHub page | Linear probe protocol is the paper's main representation test. Engagement or FER frozen results: only snippet-level (a 2026 benchmark reported frozen CLIP at 37.0% on individual DAiSEE; CLIPER preprint reported a RAF-DB linear probe of 84.29 vs 90.38 fine-tuned). I did not open either. | radford2021clip; snippets |
| (c3) MARLIN | Code CC BY-NC 4.0 (README); weights license not stated | Clip tensor (B, 3, 16, 224, 224): 16 frames at 224x224 | ViT-S 384, ViT-B 768, ViT-L 1024 (README) | Singh 2023: ViT-L 1024-d MARLIN features with a Transformer gave 65.2% test (EngageNet 4-class) alone, 66.5% test in fusion. Linear probing and fine-tuning both reported in the MARLIN paper (CelebV-HQ, CMU-MOSEI, etc.). | cai2023marlin; singh2023; GitHub |

Which candidates the two named papers used.

- **Almotairi & Rawat 2026 (ICNC):** DINOv2 (768-d) as main extractor; ImageNet-family CNNs (MobileNetV2, ResNet101, InceptionV3, EfficientNet, VGG19) and ViT as compared backbones; MLP head; head-pose features appended. They do not use HSEmotion, CLIP, or MARLIN.
- **Singh et al. 2023 (EngageNet):** OpenFace gaze, head pose, AUs, plus MARLIN ViT-L (1024-d, trained on YouTube Faces). No ImageNet CNN, no DINOv2, no CLIP.

### 3.5 Frozen embedding plus light head (Q5)

- **DINOv2:** "We evaluate the quality of features by training a simple classifier over a frozen backbone, and do not perform finetuning of the backbone weights ... we use a linear model for simplicity, ensuring a reproducible evaluation, despite the fact that classes may not be linearly separable." (Sec. on image classification evaluation.)
- **CLIP:** linear-probe (logistic regression) evaluation across 27 or more datasets (figures 6, 8, 10); FairFace section uses "a logistic regression classifier fitted ... on top of CLIP's features".
- **MARLIN:** "Following the standard evaluation protocols, we adopt Linear Probing (LP) and Fine-Tuning (FT) for downstream adaptation"; LP uses linear FC layers on frozen encoder output.
- **Affect and engagement:** Savchenko 2021 (LinearSVC, RF, SVM-RBF on frozen embeddings); Churaev 2024 (frozen extractor, small trained classifier); ViBED-Net (cached features, small heads); Abedi (frozen EmoFAN descriptors into LSTM/TCN/SVM-type heads); Almotairi 2026 (MLP head on DINOv2 embeddings).
- **Limit of the protocol.** Linear probing is the benchmark default; non-linear heads (MLP, SVM-RBF) on frozen features are common in applied affect work but are not the named "linear probing" protocol. State the head and whether the backbone was frozen.

---

## 4. Suggested BibTeX (new sources only; fields I could not verify are marked)

Keys avoid clashes with the existing .bib (which already has singh2023, liao2021, mehta2022, selim2022, vedernikov2024, abedi2024stgcn, cai2023marlin, abedi2024bag, das2024, wu2024cmose). The existing wu2024cmose entry omits a DOI; Crossref gives 10.1109/cvprw63382.2024.00466.

```bibtex
@article{savchenko2022,
  author  = {Savchenko, Andrey V. and Savchenko, Lyudmila V. and Makarov, Ilya},
  title   = {Classifying Emotions and Engagement in Online Learning Based on a Single Facial Expression Recognition Neural Network},
  journal = {IEEE Transactions on Affective Computing},
  year    = {2022},
  volume  = {13},
  number  = {4},
  pages   = {2132--2143},
  doi     = {10.1109/TAFFC.2022.3188390}
}

@article{abedi2023affect,
  author  = {Abedi, Ali and Khan, Shehroz S.},
  title   = {Affect-Driven Ordinal Engagement Measurement from Video},
  journal = {Multimedia Tools and Applications},
  year    = {2023},
  volume  = {83},
  number  = {8},
  doi     = {10.1007/s11042-023-16345-2}
  % pages: not verified
}

@article{buono2023,
  author  = {Buono, Paolo and De Carolis, Berardina and D'Errico, Francesca and Macchiarulo, Nicola and Palestra, Giuseppe},
  title   = {Assessing Student Engagement from Facial Behavior in On-Line Learning},
  journal = {Multimedia Tools and Applications},
  year    = {2023},
  volume  = {82},
  number  = {9},
  pages   = {12859--12877},
  doi     = {10.1007/s11042-022-14048-8}
  % pages: from a search-result summary, not from the publisher page
}

@inproceedings{copur2022,
  author    = {Copur, Onur and Nakip, Mert and Scardapane, Simone and Slowack, J{\"u}rgen},
  title     = {Engagement Detection with Multi-Task Training in E-Learning Environments},
  booktitle = {Image Analysis and Processing -- ICIAP 2022},
  series    = {Lecture Notes in Computer Science},
  publisher = {Springer},
  year      = {2022},
  doi       = {10.1007/978-3-031-06433-3_35}
  % pages, volume, editors: not verified
}

@inproceedings{churaev2024,
  author    = {Churaev, Egor and Savchenko, Andrey V.},
  title     = {To Kill a Student's Disengagement: Personalized Engagement Detection in Facial Video},
  booktitle = {Artificial Intelligence in Education. Posters and Late Breaking Results, Workshops and Tutorials, Industry and Innovation Tracks, Practitioners, Doctoral Consortium and Blue Sky (AIED 2024 Workshops)},
  series    = {Communications in Computer and Information Science},
  volume    = {2150},
  publisher = {Springer},
  year      = {2024},
  pages     = {329--337},
  doi       = {10.1007/978-3-031-64315-6_29}
  % booktitle wording: the PDF footer gives "AIED 2024 Workshops, CCIS 2150"; the long booktitle above is NOT verified, shorten to the footer text.
}

@inproceedings{savchenko2021sisy,
  author    = {Savchenko, Andrey V.},
  title     = {Facial Expression and Attributes Recognition Based on Multi-Task Learning of Lightweight Neural Networks},
  booktitle = {2021 IEEE 19th International Symposium on Intelligent Systems and Informatics (SISY)},
  year      = {2021},
  doi       = {10.1109/SISY52375.2021.9582508}
  % pages: not verified
}

@inproceedings{almotairi2026,
  author    = {Almotairi, Eman and Rawat, Danda B.},
  title     = {Multi-Feature-Fusion Framework for Robust Learner Engagement Recognition in Virtual Environments},
  booktitle = {2026 International Conference on Computing, Networking and Communications (ICNC)},
  year      = {2026},
  doi       = {10.1109/ICNC68183.2026.11416935}
}

@inproceedings{zhou2022keyframes,
  author    = {Zhou, Zhurong and Pu, Danqing and Yang, Fan},
  title     = {Engagement Detection of Online Learners Based on Key Frames},
  booktitle = {2022 IEEE SmartWorld, Ubiquitous Intelligence \& Computing, Scalable Computing \& Communications, Digital Twin, Privacy Computing, Metaverse, Autonomous \& Trusted Vehicles},
  year      = {2022},
  pages     = {1065--1070},
  doi       = {10.1109/SmartWorld-UIC-ATC-ScalCom-DigitalTwin-PriComp-Metaverse56740.2022.00157}
}

@article{oquab2024dinov2,
  author  = {Oquab, Maxime and Darcet, Timoth{\'e}e and Moutakanni, Th{\'e}o and Vo, Huy and Szafraniec, Marc and Khalidov, Vasil and Fernandez, Pierre and Haziza, Daniel and Massa, Francisco and El-Nouby, Alaaeldin and Assran, Mahmoud and Ballas, Nicolas and Galuba, Wojciech and Howes, Russell and Huang, Po-Yao and Li, Shang-Wen and Misra, Ishan and Rabbat, Michael and Sharma, Vasu and Synnaeve, Gabriel and Xu, Hu and Jegou, Herv{\'e} and Mairal, Julien and Labatut, Patrick and Joulin, Armand and Bojanowski, Piotr},
  title   = {{DINOv2}: Learning Robust Visual Features without Supervision},
  journal = {Transactions on Machine Learning Research},
  year    = {2024},
  month   = jan,
  url     = {https://openreview.net/forum?id=a68SUt6zFt}
}

@inproceedings{radford2021clip,
  author    = {Radford, Alec and Kim, Jong Wook and Hallacy, Chris and Ramesh, Aditya and Goh, Gabriel and Agarwal, Sandhini and Sastry, Girish and Askell, Amanda and Mishkin, Pamela and Clark, Jack and Krueger, Gretchen and Sutskever, Ilya},
  title     = {Learning Transferable Visual Models From Natural Language Supervision},
  booktitle = {Proceedings of the 38th International Conference on Machine Learning},
  series    = {Proceedings of Machine Learning Research},
  volume    = {139},
  pages     = {8748--8763},
  year      = {2021}
}

@article{luo2022clip4clip,
  author  = {Luo, Huaishao and Ji, Lei and Zhong, Ming and Chen, Yang and Lei, Wen and Duan, Nan and Li, Tianrui},
  title   = {{CLIP4Clip}: An Empirical Study of {CLIP} for End to End Video Clip Retrieval and Captioning},
  journal = {Neurocomputing},
  year    = {2022},
  volume  = {508},
  doi     = {10.1016/j.neucom.2022.07.028}
  % pages: not verified
}

% PREPRINTS (no peer-reviewed version searched for)
@article{malekshahi2024,
  author  = {Malekshahi, Somayeh and Kheyridoost, Javad M. and Fatemi, Omid},
  title   = {A General Model for Detecting Learner Engagement: Implementation and Evaluation},
  journal = {arXiv preprint arXiv:2405.04251},
  year    = {2024}
}

@article{gothwal2025vibed,
  author  = {Gothwal, Prateek and Banerjee, Deeptimaan and Biswas, Ashis Kumer},
  title   = {{ViBED-Net}: Video Based Engagement Detection Network Using Face-Aware and Scene-Aware Spatiotemporal Cues},
  journal = {arXiv preprint arXiv:2510.18016},
  year    = {2025}
}
```

---

## 5. Could not confirm

- **Savchenko et al. 2022 (TAC): the classifier on the pooled embeddings.** The HSE publication page has only the abstract. IEEE full text was not opened. The only second-hand statement is in Churaev & Savchenko 2024: "the standard deviation (std) that shows the best quality for engagement prediction [12]" (so std pooling of frame features appears to be involved) and that the later pipeline uses a "frame-attention network". I cannot say whether the 2022 paper uses an SVM, MLP, LSTM, or attention head. Do not state it in the manuscript without reading the paper. Savchenko's earlier video-level pipeline (SISY 2021) used LinearSVC or RF 1000 trees on mean/max/min/std descriptors, which is a related but different paper.
- **Selim 2022, Liao 2021, Mehta 2022, Das 2024:** frames per clip, and whether the CNN is frozen, were not confirmed (publisher pages blocked or showed only metadata). Numbers quoted for them come from search-result summaries or from other papers' comparison tables (Malekshahi lists Selim 67.48/66.39/64.67% and Liao 58.84%).
- **Buono 2023 method details** (window length, LSTM size, feature dimensions): PMC page blocked. Only the Crossref abstract was read.
- **Abedi & Khan ICPR 2024 as the peer-reviewed venue:** the .bib already records ICPR 2024 with DOI 10.1007/978-3-031-78201-5_21 and pages 321-338, consistent with a search summary ("Springer Lecture Notes in Computer Science volume on Pattern Recognition (2024, pp. 321-338)"). I did not open the publisher record. The arXiv v2 text was read for content.
- **HSEmotion input size and B2 embedding size.** Neither the GitHub README nor the arXiv text I read states the crop size or the B2 feature dimension. B0 = 1280-d is from Savchenko 2021. The license statement covers code; a separate weights license was not found.
- **ImageNet CNN input and embedding sizes:** not looked up (standard architecture values, but not verified in this session). The torchvision docs give no specific license for the weights.
- **CLIP embedding dimension per variant** and the exact list of released model names: not read from the sources opened.
- **MARLIN weights license.** README states CC BY-NC 4.0 for code only. A non-commercial license may matter if the thesis code is released; check the repository's LICENSE and weights page.
- **Frozen CLIP on DAiSEE (37.0%) and CLIPER RAF-DB linear probe (84.29 vs 90.38):** seen only in search snippets (a 2026 preprint listed in the .bib as goyal2026, and the CLIPER arXiv 2303.00193). Not opened; treat as unverified.
- **ATP and ClipBERT:** abstracts only, and the ClipBERT venue (CVPR 2021) is from my own knowledge and was not checked this session.
- **Whether peer-reviewed versions exist** for the two preprints (Malekshahi 2024, ViBED-Net 2025): not searched beyond the initial queries.
- **Almotairi & Rawat IEEE Access 2024 ("Enhancing engagement detection using spatial and motion cues")** and Malekshahi & Pourahmadi IJCNN 2024 (KNN+CNN) are cited in Almotairi 2026's references, but a search did not locate them; not included in the survey.
- **No paper found** that runs SVM, RF, MLP, and LSTM side by side on frozen per-frame embeddings for engagement, or that compares sequence models with pooling at k = 3 to 7.

## 6. URLs read

- Local PDFs: dlsu-manuscript/references/Multi-Feature-Fusion_Framework_for_Robust_Learner_Engagement_Recognition_in_Virtual_Environments.pdf; dlsu-manuscript/references/Engagement_Detection_of_Online_Learners_Based_on_Key_Frames.pdf (two other local PDFs are password-protected and were not read).
- dlsu-manuscript/myreferences.bib (existing entries only).
- https://arxiv.org/pdf/2302.00431 (Singh et al., EngageNet)
- https://arxiv.org/pdf/2106.10882 and https://arxiv.org/abs/2106.10882 (Abedi & Khan)
- https://arxiv.org/pdf/2301.06730 (Bag of States)
- https://arxiv.org/pdf/2403.17175 (ST-GCN)
- https://arxiv.org/pdf/2404.09474 (TCCT-Net)
- https://arxiv.org/pdf/2312.09066 (CMOSE)
- https://arxiv.org/pdf/2204.04020 (Copur et al.)
- https://arxiv.org/pdf/2405.04251 (Malekshahi et al.)
- https://arxiv.org/pdf/2510.18016 (ViBED-Net)
- https://arxiv.org/pdf/2103.17107 (Savchenko SISY 2021)
- https://arxiv.org/pdf/2304.07193 (DINOv2)
- https://arxiv.org/pdf/2103.00020 (CLIP) and https://proceedings.mlr.press/v139/radford21a.html
- https://arxiv.org/pdf/2211.06627 (MARLIN) and https://github.com/ControlNet/MARLIN
- https://arxiv.org/pdf/2104.08860 (CLIP4Clip)
- https://www.hse.ru/data/2025/06/30/1992585024/... (Churaev & Savchenko PDF)
- https://publications.hse.ru/en/articles/690585605 and https://publications.hse.ru/en/view/690585605 (Savchenko TAC abstract page); https://publications.hse.ru/en/chapters/587668797 (MobileEmotiFace metadata)
- https://github.com/HSE-asavchenko/face-emotion-recognition; https://github.com/sb-ai-lab/EmotiEffLib; https://github.com/echuraev/EngagementEstimator; https://github.com/openai/CLIP
- https://docs.pytorch.org/vision/stable/models.html
- https://arxiv.org/abs/2303.09162 (Savchenko ABAW-5, abstract only; arXiv, not used in claims beyond context)
- Crossref records: 10.1109/TAFFC.2022.3188390; 10.1007/s11042-023-16345-2; 10.1007/s11042-022-14048-8; 10.1109/ACCESS.2022.3206779; 10.1007/s10489-022-03200-4; 10.1007/s10489-020-02139-8; 10.1007/s00530-023-01244-1; 10.1007/s10489-023-05256-2; 10.1109/CVPRW63382.2024.00475; CMOSE (title query, DOI 10.1109/cvprw63382.2024.00466); Copur ICIAP (title query); Savchenko SISY (title query); 10.1109/ICNC68183.2026.11416935; 10.1016/j.neucom.2022.07.028
- arXiv API: id_list 2104.08860, 2206.01720, 2102.06183, 2304.07193
- Search-result summaries only (not opened): Springer pages for Selim, Mehta, Liao, Das, 10.1007/s10639-023-11814-5, 10.1007/s00521-025-11317-z (blocked or paywalled); PMC9589763 (blocked); IEEE Xplore 9893134 (empty); DOAJ (403).
