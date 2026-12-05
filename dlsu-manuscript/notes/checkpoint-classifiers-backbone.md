# Checkpoint: classifier set and backbone (your decision)

Prepared 2 Dec 2026 for the panel's comments: "If MLP and LSTM perform similarly, is keeping one redundant?" and "Include a deep network or CNN baseline". Nothing in the manuscript depends on these choices yet. Counts and classifier names are `\pending` in §1.3, §4.5 and §4.6.

Sources: `notes/research/a-classifiers-backbones.md` (topic A) and `notes/research/c1-design-decisions.md` (D9).

## 1. What the 2021+ literature shows (topic A)
1. **Recent engagement papers mostly use sequence models on many frames.** LSTM, TCN, Transformer, ST-GCN, and CNN+RNN all read 60 to 300 frames, or 10 to 20 chunks of frames. **No peer-reviewed paper was found that feeds an LSTM only 3 to 7 frames.**
2. **The few-frame papers use non-sequential heads.** Zhou 2022 uses a CNN or linear SVM on about 3 key frames. Almotairi & Rawat 2026 use attention pooling and an MLP on 8 frames.
3. **Comparisons on the same features don't favour neural heads.**
   - "Bag of States" (Abedi et al., *Multimedia Systems* 2024) uses an SVM-RBF as its main head and finds that order is not needed.
   - CLIP4Clip (*Neurocomputing* 2022) finds that simply averaging the frame features works best on small data.
   - These are indirect evidence. No paper tests sequence models against averaging at k = 3 to 7. The manuscript should say so as a limitation.
4. **Frozen pretrained features with a light head are an accepted protocol.**
   - Linear probing in DINOv2 and CLIP.
   - Savchenko: frozen EfficientNet features with SVM or Random Forest.
   - Kumar et al. 2022 (ICLR).

## 2. Candidate classifier sets
Counts cover 16 selection conditions × 2 datasets × 2 feature arms × 9 families. The same counting rule gives the old design's 590 runs and 254 comparisons. Each comparison has 1 or 5 versions.

| Set | Classifiers | Runs (total) | Planned comparisons (total) | Answers the redundancy question by |
|---|---|---|---|---|
| **A (recommended)** | SVM, RF, MLP | 2,560 | 1,188 | Dropping the LSTM. With 3–7 frames there is little order to model, it matched the MLP in the preliminary study, and order is still tested through concatenation, change and self-similarity |
| B | SVM, RF, MLP, LSTM | 3,200 | 1,456 | An LSTM vs. MLP equivalence test. Most work, and the LSTM gets 2 readouts while the others get 4 combinations |
| C | SVM, RF | 1,280 | 792 | Having no neural head. The two arms are still compared under the same heads, but nothing neural runs on the MediaPipe arm |
| D | SVM, RF, LSTM | 1,920 | 1,060 | Dropping the MLP. Uneven: the LSTM can't take the 4 combinations |

**Why A:**
- **Three different kinds of learner.** Kernel (SVM, the best in the preliminary study), tree ensemble (RF, which showed the only significant selection effect there), and neural (MLP).
- **One clean comparison.** All three take the same four frame combinations and the same two feature arms. The *same* MLP head on MediaPipe features and on CNN features isolates the features, which directly answers "are landmarks still reliable?".
- **Consequences in the text:**
  - RQ3 and Obj 3 are unchanged, since order and change are still tested.
  - The LSTM preliminary results stay in Ch. 5 as history.
  - §2.7 and §3.6–3.7 lose the LSTM-attention material.
  - Ch. 5 must explain why it was dropped.

## 3. Backbone for the learned-feature arm (frozen; only the head is trained)
| Option | Kind | Output | Precedent in engagement | Notes |
|---|---|---|---|---|
| **EmotiEffNet-B0 / HSEmotion (recommended)** | CNN pretrained on faces (VGGFace2), fine-tuned on facial expressions (AffectNet) | 1,280-d | Savchenko, Savchenko & Makarov 2022, *IEEE TAC* (Q1 journal), engagement from per-frame features of this model family | It is a **CNN**, matching Arren's wording, and face-specific. Code is Apache-2.0. Still to confirm: input size and the weights' licence |
| DINOv2 ViT-B/14 | Self-supervised vision transformer | 768-d | Almotairi & Rawat 2026 (ICNC), on EngageNet and DAiSEE | Recent foundation model under Apache-2.0, published in TMLR 2024. Not a CNN, and not face-specific |
| ResNet-50 (ImageNet) | Classic CNN | 2,048-d | Generic image baselines | Literally "a CNN", but neither face-specific nor recent. torchvision weights "may have their own licenses" |
| MARLIN | Video transformer on 16-frame clips | 1,024-d (ViT-L) | EngageNet baselines (Singh 2023) | **Not usable per frame.** It needs 16 consecutive frames, not k = 3–7 selected ones. Its licence is non-commercial |

**Why EmotiEffNet:**
- It is a CNN, which is what the panel asked for.
- It was trained on faces and expressions, the signal observers use.
- It has a Q1-journal precedent for engagement in exactly this frozen-feature setup.

DINOv2 is the alternative if you prefer the "current technology" framing.

## 4. What to tell me
1. **Classifier set:** A, B, C or D.
2. **Backbone:** EmotiEffNet-B0, DINOv2 or ResNet-50.

**Decision (2 Dec):** Set A (MLP, SVM, Random Forest), with EmotiEffNet-B0 on a tight face crop. Applied; see study guide D64–D65.

Once you choose, I will fill §1.3 (Task and classifiers), §3.6–3.7, §4.5 (classifiers and the learned-feature head), the family counts in §4.6 and §5.2.1, Algorithm 5.2, and the abstract.
