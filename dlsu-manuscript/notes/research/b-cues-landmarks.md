# Topic B: Visible engagement cues and the reliability of facial landmarks

Researched 2026-12-02. All quotes are exact text I read from the source (PDF text extracted locally, or publisher/arXiv/Crossref page). Where an item could not be read, it is in "Could not confirm". Sources already in `myreferences.bib` are marked EXISTING.

## 1. Summary

1. **EngageNet defines levels by visible behaviour, and "Not Engaged" is a gaze/glance definition.** Singh et al. (ICMI 2023): "Not Engaged" is "a wholly disengaged subject, such as one who frequently glances away from the screen". "Barely Engaged" is "the individual fidgets restlessly in the chair or hardly opens his or her eyes". "Highly Engaged" is "entirely attentive and glued to the screen". The paper gives no durations for these cues. It states only that clips are 10 s because "engagement level varies over time in long videos".
2. **No 2021+ source I found measures how long glances, blinks or leaning last in engagement video.** The timing evidence is indirect. Lee et al. (CVPRW 2022) state that mind-wandering shifts "occur from 5- to 30-seconds intervals" and found long-window eye-aspect-ratio (partial drowsiness) the strongest webcam feature. Abe (2023) gives clinical blink and microsleep cutoffs (<250 ms fast closure; >500 ms microsleep). A "brief event vs sustained state" split is therefore the thesis's own inference, not a finding.
3. **Nothing I found shows that velocity peaks or changepoints of landmarks isolate engagement cues from other movement.** Lee et al. report a confound: "some participants rotated their heads to find the keyboard button, which is unrelated to the lecture". Abedi & Khan's Grad-CAM shows the ST-GCN attends to iris, eye, jawline and eyebrow landmarks at frames where the student looks away, uses a phone, or has nearly closed eyes. That is evidence that the cues are in the landmark time series, not that selection finds them.
4. **Landmark/head-pose signals stay competitive on EngageNet (validation accuracy, 4-class).** OpenFace gaze+head pose+AU Transformer: 69.10. Adding MARLIN appearance embeddings: 68.49 (no gain). Abedi & Khan ST-GCN on MediaPipe landmarks: 69.37 (nonordinal), 71.24 (ordinal). TCCT-Net with only two head-pose rotation signals: 68.91. End-to-end frame models were lower: ResNet+TCN 54.72, EfficientNetB7+LSTM 57.57, +Bi-LSTM 58.94 (TCCT-Net Table 1). I found no 2021+ result on EngageNet where appearance features clearly beat landmarks.
5. **Face absence: one peer-reviewed source ties it to disengagement.** Abedi & Khan: "an occluded or absent face, and consequently non-detected facial landmarks, correspond to lower levels of engagement or disengagement", and the ST-GCN "was able to correctly classify most samples with occluded or absent faces ... as Not-Engaged". It is also a stated limitation. DAiSEE's authors list occlusion, low illumination and turning away as causes of misclassification. Note-taking (looking down) was not addressed by any source I found.
6. **MediaPipe regresses all 478 points every time a face is accepted, including hidden ones.** Kartynnik et al. (CVPRW 2019): "The model is able to complete a face that is slighly occluded or crossing the image boundary." z comes from synthetic supervision only.
7. **The face landmark model gives no per-landmark visibility.** Its outputs are 478 landmarks plus one face-presence flag, and blendshapes come from a separate model. The Tasks `NormalizedLandmark` has `visibility`/`presence` fields documented as "Should stay unset if not supported". The BlazePose card, by contrast, outputs a 33x5 array with visibility and presence. I could not locate an official statement that the face fields are empty (see Could not confirm).
8. **Official limits on rotation and occlusion.** The Face Mesh V2 model card (Sept 2022 version) says it is "not suitable for detecting faces: looking away from the camera (more than 80°) ... only partially visible (less than 50% of the face)". The BlazeFace (short range) detector card lists "Detecting faces looking away from the camera" as out-of-scope and gives in-scope attributes of roll/pitch within 45° and yaw not above 90°. So a face turned well away is expected to fail at detection, and the frame is dropped. A glance that leaves a detectable face still gives landmarks of reduced accuracy.
9. **Defaults.** `min_face_detection_confidence` = 0.5, `min_face_presence_confidence` = 0.5, `min_tracking_confidence` = 0.5 (Face Landmarker docs). The model card says the face flag is "used in tracking mode to detect that the face was lost and the face detector should be applied". Official card errors: IOD-normalised MAE 2.62% (tracking) and 3.24% (reacquisition from the detector) on 1,700 smartphone selfies, against 2.56% between human annotators.
10. **Independent accuracy evidence is thin.** The one peer-reviewed independent evaluation I could verify is Hammadi et al. (Sensors 2022), head pose against optoelectronic motion capture: MediaPipe mean error 11.0° yaw and 7.0° pitch, with accuracy dropping once rotation reached about 30°. It did not test Dlib. I found no peer-reviewed 2021+ study that compares MediaPipe landmark error against ground truth under controlled occlusion.

## 2. Sources table

| Key | Authors, year | Title | Venue | DOI / URL | Policy check | Supports |
|---|---|---|---|---|---|---|
| singh2023 (EXISTING) | Singh, Hoque, Zeng, Wang, Ikeda, Dhall, 2023 | Do I Have Your Attention: A Large Scale Engagement Prediction Dataset and Baselines | ICMI '23 (peer-reviewed conference), pp. 174-182 | 10.1145/3577190.3614164; arXiv 2302.00431 | 2021+ top venue (ICMI) | Level definitions, 10 s clips, OpenFace gaze/head-pose/AU baselines |
| gupta2016 (EXISTING) | Gupta et al., arXiv v1 2016 (versions to 2022) | DAiSEE: Towards User Engagement Recognition in the Wild | arXiv 1609.01885 | https://arxiv.org/abs/1609.01885 | PREPRINT. A search found no journal version; dataset page cites the arXiv paper | 10 s clips, posture hypothesis, misclassification causes |
| abedi2024stgcn (EXISTING) | Abedi & Khan, 2024 | Engagement Measurement Based on Facial Landmarks and Spatial-Temporal Graph Convolutional Networks | ICPR 2024, Springer LNCS pp. 321-338 | 10.1007/978-3-031-78201-5_21; arXiv 2403.17175 | 2021+ top venue (ICPR); venue per Crossref check noted in bib | Landmarks, absent-face finding, Grad-CAM, EngageNet numbers |
| vedernikov2024 (EXISTING) | Vedernikov et al., 2024 | TCCT-Net | CVPR Workshops 2024 | 10.1109/CVPRW63382.2024.00475; arXiv 2404.09474 | 2021+ top venue workshop | Head-pose-only signals on EngageNet |
| kartynnik2019 (NEW) | Kartynnik, Ablavatski, Grishchenko, Grundmann, 2019 | Real-time Facial Surface Geometry from Monocular Video on Mobile GPUs | CVPR 2019 Workshop on Computer Vision for AR/VR, Long Beach (per arXiv comments) | arXiv 1907.06724 | Method origin | 468-point mesh, occlusion completion, face flag, IOD-MAD 2.56% annotator baseline |
| grishchenko2020 (NEW) | Grishchenko, Ablavatski, Kartynnik, Raveendran, Grundmann, 2020 | Attention Mesh: High-fidelity Face Mesh Prediction in Real-time | CVPR 2020 Workshop on Computer Vision for AR/VR, Seattle (per arXiv comments) | arXiv 2006.10962 | Method origin | Iris and lip/eye regions, 30K photos |
| mp-fm2 (NEW) | Yan, Grishchenko (Google), model card, 15 Sep 2022 | MediaPipe Face Mesh V2 Model Card | Official model card (not peer-reviewed) | https://huggingface.co/litert-community/MediaPipe-FaceLandmarker (PDF "Model Card MediaPipe Face Mesh V2.pdf") | Official documentation | Limits on rotation/occlusion, face flag, accuracy |
| mp-bf (NEW) | Bazarevsky et al., Google, model card, 9 Jun 2021 | MediaPipe BlazeFace Model Card (Short Range) | Official model card | https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf | Official documentation | Detector limits |
| mp-docs (NEW) | Google, accessed 2026-12-02 | Face landmark detection guide | developers.google.com/edge/mediapipe | https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker | Official documentation | Defaults, outputs |
| hammadi2022 (NEW) | Hammadi, Grondin, Ferland, Lebel, 2022 | Evaluation of Various State of the Art Head Pose Estimation Algorithms for Clinical Scenarios | Sensors 22(18):6850 (journal) | 10.3390/s22186850 | 2021+ journal | MediaPipe vs OpenFace 2.0 vs 3DDFA_V2 head pose errors |
| lee2022 (NEW) | Lee, Kim, Park, Kim, Lee, 2022 | Predicting Mind-Wandering with Facial Videos in Online Lectures | CVPR 2022 Workshops (CVPM), pp. 2104-2113 per CVF (other indexes say 2103-2112) | https://openaccess.thecvf.com/content/CVPR2022W/CVPM/html/Lee_Predicting_Mind-Wandering_With_Facial_Videos_in_Online_Lectures_CVPRW_2022_paper.html | 2021+ top venue workshop | Webcam cues (EAR, gaze, head movement), windows, confounds |
| abe2023 (NEW) | Abe, 2023 | PERCLOS-based technologies for detecting drowsiness: current evidence and future directions | Sleep Advances 4(1):zpad006 (journal) | 10.1093/sleepadvances/zpad006 | 2021+ journal | Fast-closure vs microsleep cutoffs |
| bosch2022 (NEW, optional) | Bosch & D'Mello, 2022 | Can Computers Outperform Humans in Detecting User Zone-Outs? Implications for Intelligent Interfaces | ACM Trans. Computer-Human Interaction 29(2) | 10.1145/3481889 | 2021+ journal | Face and upper-body video of the 10 s before a mind-wandering report |
| ucar2022 (NEW, weak) | Uçar & Özdemir, 2022 | Recognizing Students and Detecting Student Engagement with Real-Time Image Processing | Electronics 11(9):1500 (journal) | 10.3390/electronics11091500 | 2021+ journal; the quote is that paper's description of earlier work, so second-hand | "No face" treated as low concentration |
| rahman-warwick (NEW, weak) | Rahman, Woodman, Donzella | Advancing Blink Detection in Driver Monitoring with Improved Eye Landmark Analysis | Accepted manuscript on Warwick WRAP; venue and year not confirmed | http://wrap.warwick.ac.uk/192099 | Other (venue unconfirmed); use only as supporting | MediaPipe depends on external face detection; distorted landmarks looking down |
| frajtag2025 (NEW, weak) | Frajtag, Švaco, Šuligoj, 2025 | Evaluation of facial landmark localization performance in a surgical setting | PREPRINT, arXiv 2507.18248 (no venue listed; peer-reviewed version not searched for) | https://arxiv.org/abs/2507.18248 | Preprint | Only abstract read; not used for claims |

## 3. Details per source

### 3.1 EngageNet (Singh et al. 2023, ICMI '23)
- ICMI '23, Paris, pp. 174-182 (page header of the arXiv v2 PDF; Crossref lists the container as International Conference on Multimodal Interaction, 2023, pp. 174-182).
- Data: ~11.3K clips of 10 s, 127 participants. Classes: Highly Engaged 48.57%, Engaged 20.97%, Barely Engaged 12.3%, Not Engaged 18.16%.
- Definitions, section 3.2.3: "Not Engaged" denotes a wholly disengaged subject, such as one who "frequently glances away from the screen and appears disinterested". "Barely Engaged" refers to being "only minimally attentive, like when the individual fidgets restlessly in the chair or hardly opens his or her eyes". "Engaged" refers to participants "interested in the content, such as when they interact with the video and appear to like it". "Highly Engaged" refers to a subject who "appears to be entirely attentive and glued to the screen". These definitions are adopted from Kaur et al.
- Why 10 s (section 3.2.2): "This was performed as the engagement level varies over time in long videos [6]." Whitehill et al. "noted that 10 sec videos were intuitive from labeling perspective."
- Features (section 4.1): OpenFace 2.0 head pose, gaze and AUs, with "A window of frames' worth of features" summarised by mean and SD. Validation accuracy (Table 4, Transformer): Gaze 55.45; Gaze + Head Pose 64.45; Gaze + Head Pose + AU 69.10 (test 67.61). Table 5 (fusion with MARLIN): validation 68.49, test 66.5.
- Introduction (motivation, not a result): instructors judge interest "by looking for signs like head nodding and yawning".
- No timing of cues is given.

### 3.2 DAiSEE (Gupta et al.)
- 12,583 snippets collected, 9,068 after cleaning; "each 10 seconds long. This duration is chosen as Jacob Whitehill [5] observed that 10-second labeling tasks are more intuitive."
- Posture hypothesis: the dataset "allows interested researchers to study the relevance of nonfacial cues such as upper body postures on user engagement (for example, a laidback posture could indicate higher levels of boredom, while an upright posture could indicate high levels of engagement)". This is stated as a possibility, not a measured result.
- Failure cases, "Face Occlusion/Lack of Frontal Pose": "the hair of a female user covering her face or a user using his/her hands to cover parts of the face". "distractions such as opening doors or people walking by caused the subject to turn around, hiding frontal facial features, thus resulting in misclassification". Low illumination: "the faces are not clearly visible".
- Related: commercial software "shows a user to be attentive even if the user's eyes are closed or the user is looking away from the screen."
- Status: PREPRINT. A search found no journal version. A bib entry exists already.

### 3.3 Abedi & Khan 2024 (ICPR 2024)
- Input (section 3): "sequences of facial landmarks extracted from consecutive video frames through MediaPipe [14, 20] are analyzed by ST-GCN". "only 68 of the 3D facial landmarks, which match those identified by the Dlib framework [37], in addition to the 10 3D iris landmarks, making a total of 78 landmarks, are utilized."
- Claim that landmarks carry the cues: "The 3D facial landmarks encapsulate crucial spatial-temporal information pertinent to head pose [17], AUs [18], eye gaze [20], and affect".
- EngageNet validation (Table 1): ST-GCN 0.6937, ordinal ST-GCN 0.7124, versus 0.6910 for the Transformer on gaze+head pose+AU (+MARLIN), "outperforms previous methods". Quote: "making the proposed method ordinal further improves the state-of-the-art by 3.1%".
- Single features in earlier work: "head pose achieves better results compared to AUs, which is better than eye gaze."
- Grad-CAM (section 4.3): when "the student is not looking at the camera (computer screen) and is looking elsewhere, landmarks on the iris, eye, and jawline show higher values"; for a student "playing with their phone", jawline, eye, iris and eyebrow landmarks; for nearly closed eyes, "higher class activation map values on the eye and iris landmarks". The examples are single-frame illustrations from the beginning, middle and end of clips. They do not give durations.
- Limitation (conclusion): "A limitation of the proposed method is its reliance on the quality of facial landmarks detected by MediaPipe. In the context of engagement measurement in virtual learning sessions, an occluded or absent face, and consequently non-detected facial landmarks, correspond to lower levels of engagement or disengagement. Our developed ST-GCN was able to correctly classify most samples with occluded or absent faces, i.e., no facial landmarks, as Not-Engaged."
- The text I read does not say how missing-face frames are filled. Check this before claiming anything about their handling.
- Peer-reviewed venue: ICPR 2024 (Springer LNCS), already verified in the bib comment. The thesis's dropped-frame rule differs from this paper's handling, which is not stated.

### 3.4 TCCT-Net (Vedernikov et al., CVPRW 2024)
- Features via OpenFace (not MediaPipe): "pre-processing is conducted to extract behavioral features using the OpenFace library [5]". EngageNet clips: 30 fps, 300 frames, trimmed to 280.
- Abstract: "utilizing only two behavioral features (head pose rotations) compared to the 98 used in baseline models."
- Results (section 5): "TCCT-Net achieves a validation accuracy of 68.91% by analyzing merely 2 signals", against "54.72%, 57.57%, and 58.94%" for ResNet+TCN (50 frames), EfficientNetB7+LSTM and +Bi-LSTM (60 frames). Head Pose alone 68.91%, Eye Gaze alone 64.33%.
- It is a time-series (temporal-frequency via continuous wavelet transform) model on a full 280-frame signal. It does not use frame selection.

### 3.5 Lee et al. 2022 (CVPRW), mind-wandering from webcam
- Data: 37 participants, 15 usable, 1,100 probes, 640p 30 fps. Features: 6 EAR, 14 emotion, 13 gaze, 16 head-movement.
- Timing: "Shifts towards mind-wandering occur from 5- to 30-seconds intervals [30]". They used "only the last 20 seconds of 40 second intervals". EAR is described as reflecting "both short-term effects (e.g., blinks) and long-term consequences (e.g., drowsiness)". They smoothed to suppress blinks and used long-term EAR variation: "we aim to extract partial drowsiness from long-term EAR variations."
- Results: "every EAR feature (mean, SD, 1q, 2q, 3q, and MAD) showed strong significance with p < 0.01"; AUROC 0.67 versus 0.56 for the gaze-only baseline. Authors recommend "utilizing various landmark-based features rather than gazes".
- Confound: "some participants rotated their heads to find the keyboard button, which is unrelated to the lecture."
- Face-detection gaps: "Missing values due to face detection failures are linearly interpolated." Limitation: "students should avoid direct light and brighten the scene to detect their faces and eyes." They removed videos where "we could not observe face boundaries due to low luminance".
- Task is mind-wandering probes, not engagement levels, so it supports cue plausibility only.

### 3.6 Eye-closure timing (Abe 2023, Sleep Advances)
- "PERCLOS can be defined as the percentage of time that the eyes are more than 80% closed".
- "The definitions of fast eyelid closure include <250 ms" (other cutoffs <400 ms, <500 ms listed). Microsleeps: "behavioral microsleeps, defined as an eye closure duration of >500 ms" (a cited night-shift driving study). This is a driving/clinical source, not a learning-video one. Use it only to say blinks are short events and drowsy closures are longer.
- Not found: a 2021+ source on yawn duration.

### 3.7 Face absence in other work
- Uçar & Özdemir (Electronics 2022), describing an earlier system: "The image frames are marked as low concentration in which the face could not be detected; medium concentration in which the face was detected but one of the eyes could not be detected; high concentration in which the face and both eyes were detected." It is a heuristic from another system, not an empirical result. I did not read the last 16K characters of the page.
- Bosch et al. (IUI 2015, found via search; older than the policy window; not opened fully): "A quarter (25%) of the instances were discarded because FACET was not able to register the face; pose or position, occlusions from hand-to-face gestures, and rapid movements can all cause face registration errors." This supports the confound list, but it is outside the 2021+ window, so use only if needed and label it older.
- Local PDF "Engagement Detection of Online Learners Based on Key Frames" (IEEE SmartWorld 2022), related work: "if the eyes are closed at a certain moment, it will be considered as sleeping, but it may actually be blinking." Useful as a statement of why single frames mislead.

### 3.8 MediaPipe origin papers
- Kartynnik et al.: 468-vertex mesh; "super-realtime inference speed on mobile GPUs (100-1000+ FPS...)", "prediction quality that is comparable to the variance in manual annotations of the same image". A "face flag" output "produces the probability of the event that a reasonably aligned face is indeed present in the provided crop"; the detector is re-run only "in the rare events of re-acquisition (after the probability predicted by the face flag falls below the appropriate threshold)". They state the second network gets faces "reasonably centered and aligned ... to save some model representational capacity that could otherwise be spent on handling the cases with substantial rotation and translation".
- Occlusion: "The model is able to complete a face that is slighly occluded or crossing the image boundary." [typo in source]
- z: "the zcoordinates are left intact; the only source of supervision for them being the synthetic 3D rendering" and "depth predictions being thus not metrically accurate".
- Human baseline: 11 annotators on 58 images, "The estimated IOD MAD error was 2.56%."
- Venue: arXiv comments read "CVPR Workshop on Computer Vision for Augmented and Virtual Reality, Long Beach, CA, USA, 2019". I did not open the workshop proceedings page itself.
- Attention Mesh (Grishchenko et al. 2020): arXiv comments "CVPR Workshop on Computer Vision for Augmented and Virtual Reality, Seattle, WA, USA, 2020". Dataset: "30K in-the-wild mobile camera photos"; "The Z coordinate was approximated using a synthetic model." Adds eye, iris and lip submodels; "Each eye submodel predicts the iris as a separate output".

### 3.9 Official MediaPipe documentation and model cards
Face Landmarker guide (developers.google.com, read 2026-12-02):
- `running_mode`: "`IMAGE`: Single image inputs. `VIDEO`: Decoded frames of a video." Default `IMAGE`.
- `num_faces` default 1.
- `min_face_detection_confidence`: "The minimum confidence score for face detection to be considered successful." Default 0.5.
- `min_face_presence_confidence`: "The minimum confidence score for face presence in landmark detection." Default 0.5.
- `min_tracking_confidence`: "The minimum confidence score for face tracking to be considered successful." Default 0.5.
- `output_face_blendshapes`: "52 face blendshape scores", default False. Outputs: "478 3D facial landmarks per face normalized by image width and height".
- The page says nothing about occlusion or head-rotation limits.
- Legacy Face Mesh doc (mediapipe.readthedocs.io): `static_image_mode` true means "face detection runs on every input image". By inference, IMAGE mode in the Tasks API re-detects on every frame, so each frame is a "reacquisition" in the model card's terms (not verified for Tasks IMAGE mode; flag as inference).

Face Mesh V2 model card (15 Sep 2022; PDF text extracted, some letter pairs such as "ti" are missing in the extraction, so I quote the readable parts):
- Outputs: "Facial surface represented as 478 3D landmarks", z "relative to the face center of mass".
- Face flag: "indicating the likelihood of the face being present in the input image. Used in tracking mode to detect that the face was lost and the face detector should be applied to obtain a new face position. Face probability threshold is set at 0.5 by default and can be adjusted."
- Limitations: "Videos should be captured in 'selfie' mode. As such, it's not suitable for detecting faces: looking away from the camera (more than 80°), inclined from the vertical orientation (more than 8°) [sic as extracted; the same card lists tolerance of "8° roll"], only partially visible (less than 50% of the face), located too far away from the camera". Environment: "When degrading the environment light, noise, motion or face overlapping conditions one can expect degradation of quality and increase of 'jittering'".
- Accuracy: IOD MAE, tracking mode 2.62% (mean over 1,700 images, 17 regions), reacquisition 3.24%; human-annotator discrepancy 2.56%. Release notes: the 09/15/2022 version is "more accurate (2.88 -> 2.76 IOD MAE), and predicts 10 additional iris landmarks." Evaluation images are smartphone front-camera selfies, so webcam and head-turned clips are out of distribution.
- 2D only: "the z-coordinate is obtained from synthetic data, so ... only 2D coordinates are employed" in the evaluation.

BlazeFace short-range card (9 Jun 2021): out-of-scope: "Detecting faces looking away from the camera, significantly inclined from the vertical orientation, or individuals' back of the head" and "Detecting people too far away from the camera (e.g. further than 2 meters)". Attributes: "Face roll and pitch (tilt) angles should be not more than 45 degrees away from the straight orientation. The yaw (pan) angle should not exceed 90 degrees." "Face bounding box sides should be at least 20% of the corresponding image sides." "At least 70% of the face bounding box should lie inside the input image." Trade-off: "sensitive to face position, scale and orientation in the input image".

Visibility/presence:
- Tasks API `NormalizedLandmark` (source, `landmark.py`): "visibility: Landmark visibility. Should stay unset if not supported. Float score of whether landmark is visible or occluded by other objects." "presence: ... Should stay unset if not supported."
- The Face Mesh V2 card lists no per-landmark visibility. The BlazePose GHUM card lists "33x5 array corresponding to (x, y, z, visibility, presence)" and out-of-scope "Head is not visible", "People too far away from the camera (e.g. further than 14 feet/4 meters)", and says the model "was trained and evaluated both on visible and hidden points". I did not open the Pose Landmarker (lite) task page itself.

### 3.10 Independent accuracy evidence
- Hammadi et al., Sensors 2022: head pose from video vs optoelectronic baseline, clinical setting. Quotes: "the mean error reaches 14.1° and 11.0° for OpenFace 2.0 and MediaPipe, respectively"; "under large rotations (Yaw) and flexion/extension angles (Pitch), both Openface 2.0 and MediaPipe accuracy reduces"; "error unexpectedly increased to 26° with OpenFace 2.0 when rotation exceeded 40°. Similar behaviour occurred with MediaPipe when rotation reached 30°"; "This failure is mainly caused by the inaccuracy of facial landmarks detection". Per-axis: OpenFace 12.37° yaw / 14.12° pitch; MediaPipe 11.00° yaw / 7.00° pitch. Dlib was not tested (it appears only in the introduction and Table 1), so I cannot support any Dlib comparison from it. The setting is clinical, with a seated participant and a RealSense camera, not learning video. The quoted numbers came from the MDPI HTML page through a summarising reader; check against the full text before printing.
- Rahman et al. (WRAP accepted manuscript, venue unconfirmed): "Dlib, Mediapipe, and FAN rely on external face detection as a precursor to landmark prediction. When face detection fails due to factors like large head rotations or poor lighting, this causes downstream landmark prediction to be skipped. Additionally, they often produce distorted landmarks for non-frontal poses such as looking down." They also say, "While widely used models like MediaPipe, Dlib, and FAN perform well on static images, they often struggle with video data". Support for the thesis's dropped-frame and looking-down concerns, but venue unconfirmed, so cite only as supporting.
- Frajtag et al. 2025 (arXiv preprint): only the abstract was read; it reports precision changes at larger yaw and pitch. Not used.

## 4. Suggested BibTeX (new sources only; verified fields only; others marked)

```bibtex
% Checked: arXiv 1907.06724 abs page (comments: CVPR Workshop on Computer Vision for AR/VR, Long Beach, 2019). Proceedings pages/DOI not verified.
@inproceedings{kartynnik2019,
  author    = {Kartynnik, Yury and Ablavatski, Artsiom and Grishchenko, Ivan and Grundmann, Matthias},
  title     = {Real-time Facial Surface Geometry from Monocular Video on Mobile {GPUs}},
  booktitle = {{CVPR} Workshop on Computer Vision for Augmented and Virtual Reality},
  address   = {Long Beach, CA, USA},
  year      = {2019},
  note      = {arXiv:1907.06724}
}

% Checked: arXiv 2006.10962 abs page (comments: CVPR Workshop on Computer Vision for AR/VR, Seattle, 2020). Pages/DOI not verified.
@inproceedings{grishchenko2020,
  author    = {Grishchenko, Ivan and Ablavatski, Artsiom and Kartynnik, Yury and Raveendran, Karthik and Grundmann, Matthias},
  title     = {Attention Mesh: High-fidelity Face Mesh Prediction in Real-time},
  booktitle = {{CVPR} Workshop on Computer Vision for Augmented and Virtual Reality},
  address   = {Seattle, WA, USA},
  year      = {2020},
  note      = {arXiv:2006.10962}
}

% Checked: MDPI page (Sensors 22(18), 6850, published 10 Sep 2022).
@article{hammadi2022,
  author  = {Hammadi, Yassine and Grondin, Fran{\c{c}}ois and Ferland, Fran{\c{c}}ois and Lebel, Karina},
  title   = {Evaluation of Various State of the Art Head Pose Estimation Algorithms for Clinical Scenarios},
  journal = {Sensors},
  year    = {2022},
  volume  = {22},
  number  = {18},
  pages   = {6850},
  doi     = {10.3390/s22186850}
}

% Checked: CVF open-access listing (CVPR 2022 Workshops), authors from the PDF. Page range differs between indexes (2104-2113 on CVF; 2103-2112 elsewhere): confirm on the CVF page before printing. DOI not verified.
@inproceedings{lee2022pafe,
  author    = {Lee, Taeckyung and Kim, Dain and Park, Sooyoung and Kim, Dongwhi and Lee, Sung-Ju},
  title     = {Predicting Mind-Wandering with Facial Videos in Online Lectures},
  booktitle = {Proceedings of the {IEEE/CVF} Conference on Computer Vision and Pattern Recognition Workshops ({CVPRW})},
  year      = {2022},
  pages     = {2104--2113}
}

% Checked: PMC page (Sleep Advances 4(1), zpad006, 2023).
@article{abe2023,
  author  = {Abe, Takashi},
  title   = {{PERCLOS}-based technologies for detecting drowsiness: current evidence and future directions},
  journal = {Sleep Advances},
  year    = {2023},
  volume  = {4},
  number  = {1},
  pages   = {zpad006},
  doi     = {10.1093/sleepadvances/zpad006}
}

% Checked: Crossref (ACM TOCHI 29(2), 2022). Article number and page range not read.
@article{bosch2022zoneout,
  author  = {Bosch, Nigel and D'Mello, Sidney K.},
  title   = {Can Computers Outperform Humans in Detecting User Zone-Outs? Implications for Intelligent Interfaces},
  journal = {ACM Transactions on Computer-Human Interaction},
  year    = {2022},
  volume  = {29},
  number  = {2},
  doi     = {10.1145/3481889}
}

% Checked: MDPI page (Electronics 11(9), 1500, 2022). Cite only as describing an earlier system.
@article{ucar2022,
  author  = {U{\c{c}}ar, Mustafa U{\u{g}}ur and {\"O}zdemir, Ersin},
  title   = {Recognizing Students and Detecting Student Engagement with Real-Time Image Processing},
  journal = {Electronics},
  year    = {2022},
  volume  = {11},
  number  = {9},
  pages   = {1500},
  doi     = {10.3390/electronics11091500}
}

% Official model cards (Google). Year from the date printed on each card.
@misc{mpfacemeshv2card,
  author       = {Yan, Geng and Grishchenko, Ivan},
  title        = {{MediaPipe} Face Mesh {V2} Model Card},
  year         = {2022},
  howpublished = {Google model card, version dated 15 September 2022},
  url          = {https://huggingface.co/litert-community/MediaPipe-FaceLandmarker},
  note         = {Accessed 2026-12-02}
}

@misc{mpblazefacecard,
  author       = {Bazarevsky, Valentin and Kartynnik, Yury and Ablavatski, Artsiom},
  title        = {{MediaPipe} {BlazeFace} Model Card (Short Range)},
  year         = {2021},
  howpublished = {Google model card, dated 9 June 2021},
  url          = {https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf},
  note         = {Accessed 2026-12-02}
}

@misc{mpfacelandmarkerdocs,
  author       = {{Google}},
  title        = {Face landmark detection guide},
  howpublished = {MediaPipe Solutions documentation},
  url          = {https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker},
  note         = {Accessed 2026-12-02}
}
```
The existing entries singh2023, gupta2016, abedi2024stgcn and vedernikov2024 can be reused as they are. Consider adding the ICMI venue note ("ICMI '23, Paris") if the manuscript does not already show it.

## 5. Could not confirm

- **Face-landmark visibility.** I could not find an official statement that the Face Landmarker leaves `visibility`/`presence` unset. A search snippet pointed to GitHub issue #5452 ("Visibility score in FaceLandmarker detection is always zero"), but opening that URL returned an unrelated issue. I treated that as unverified and did not use it. Check empirically by printing `landmark.visibility` and `landmark.presence` from a Face Landmarker result.
- **Behaviour of IMAGE mode in the Tasks API.** The re-detection on every frame is documented for the legacy `static_image_mode=True` only. For the Tasks API it is inference.
- **What the card's "inclined from the vertical orientation (more than 8°)" means exactly.** The PDF extraction drops letter pairs; the card's attribute list gives "8° roll" as tolerance. I read it as roll, but did not see the card rendered.
- **Pose Landmarker (lite) page.** I read only the BlazePose GHUM 3D model card (33 keypoints with visibility and presence; "Head is not visible" out of scope). The lite-model task page and how it handles upper-body-only webcam framing were not opened.
- **Peer-reviewed 2021+ comparisons of MediaPipe landmark error against ground truth or against OpenFace/Dlib under occlusion.** Not found. Candidates seen only as search snippets and not verified: a landmark comparison paper "A Comparison of Face Landmark Detection Techniques", a micro-expression comparison (MediaPipe vs OpenFace), and an occluded-face study with stable-diffusion completion. Hammadi (2022) does not test Dlib, contrary to what a search summary claimed.
- **Peer-reviewed venue for the Warwick blink-detection paper** (EyeTrackNet) and its year.
- **DAiSEE peer-reviewed version.** None found; the dataset page also asks users to cite Kamath et al. (WACV 2016) alongside the arXiv paper.
- **2021+ evidence on duration of glances, head turns, leaning back or fidgeting in learning video.** Not found. There is also no 2021+ source I could read on yawn duration, and none on note-taking (looking down) as a confound.
- **Any source showing that content-based frame selection (velocity peaks, changepoints) separates engagement cues from other movement.** Not found.
- **Appearance beating landmarks on EngageNet/DAiSEE.** Not found for 2021+ peer-reviewed work. A local PDF (Almotairi & Rawat, ICNC 2026) reports "DINOv2 + Head Pose 88%", but its setup used 70 training and 20 validation videos, so it is not comparable with the EngageNet validation split. The accuracy source is a table in the local PDF, and I did not check its split in detail. Abedi & Khan's Table 3 frame-stride ablation (0.6813-0.6907) is quoted from the existing bib note; I did not re-read the table values.
- **Hammadi per-axis numbers** (12.37/14.12 and 11.00/7.00) were read through a summarising reader; the abstract's 14.1° and 11.0° were confirmed in the same pass. Re-check against the full text before printing.
- **Lee et al. page range** (2104-2113 vs 2103-2112).

## 6. URLs read

- https://arxiv.org/pdf/2302.00431 (EngageNet, saved PDF read with pdftotext); https://api.crossref.org/works/10.1145/3577190.3614164
- https://arxiv.org/pdf/1609.01885 (DAiSEE); https://people.iith.ac.in/vineethnb/resources/daisee/ (via search snippet only)
- https://arxiv.org/pdf/2403.17175v2 (Abedi & Khan)
- https://arxiv.org/pdf/2404.09474 (TCCT-Net)
- https://arxiv.org/abs/1907.06724 and https://arxiv.org/pdf/1907.06724
- https://arxiv.org/abs/2006.10962 and https://arxiv.org/pdf/2006.10962
- https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker
- https://huggingface.co/litert-community/MediaPipe-FaceLandmarker (and its "Model Card MediaPipe Face Mesh V2.pdf")
- https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf
- https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf
- https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/tasks/python/components/containers/landmark.py
- https://mediapipe.readthedocs.io/en/latest/solutions/face_mesh.html
- https://www.mdpi.com/1424-8220/22/18/6850 (Hammadi et al.)
- https://nmsl.kaist.ac.kr/pdf/CVPRW22_PAFE.pdf (Lee et al.); search listing at openaccess.thecvf.com
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10108649/ (Abe 2023); https://pmc.ncbi.nlm.nih.gov/articles/PMC4957187 (Alvaro et al. 2016, J Clin Sleep Med; read but outside the policy window, not cited above)
- https://api.crossref.org/works/10.1145/3481889 (Bosch & D'Mello)
- https://www.mdpi.com/2079-9292/11/9/1500 (Uçar & Özdemir; first 100,000 characters)
- https://wrap.warwick.ac.uk/id/eprint/192099/1/WRAP-Advancing-link-detection-driver-monitoring-improved-eye-25.pdf
- https://arxiv.org/abs/2507.18248 (abstract only)
- Local: `dlsu-manuscript/references/` PDFs (Key Frames 2022, Multi-Feature-Fusion 2026, Behavior-Guided 2026) for the quoted lines only; `dlsu-manuscript/myreferences.bib` for existing entries.
