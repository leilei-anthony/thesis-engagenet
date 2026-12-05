# Topic E: candidate second and third datasets (checked 1–2 Dec 2026)

This is the verification record for the §2.2 dataset paragraph and the CASED row in Table 2.1. The pages were read by web-fetch agents in the 1–2 Dec planning session, and their reports are summarized here. Policy notes are in brackets.

## CMOSE public release (`cmose2024release`; the paper is `wu2024cmose`, CVPRW 2024)
- **Read:** https://huggingface.co/datasets/zhangchengpu/CMOSE, the dataset card and the file tree (`/tree/main`). The project page https://jasonwuchi.github.io/CMOSE/ was also read.
- **File tree:** `ratings/`, `README.md`, `final_data_1.json` (257 MB), `label_results_w_audio_final.json` (9.15 GB), `new_bert_ac_dict.json` (200 MB), `secondFeature.zip` (3.95 GB). It contains **no video files**.
- **The card describes features only:**
  - "We extract the second level features from OpenFace… stored under 'secondfeature/videoX_Y_personZ.csv'."
  - "One I3D vector is extracted for each clip."
  - "We use ParselMouth to extract the acoustics features."
- **Licence tag:** cc-by-sa-4.0.
- **Venue (project page):** "CVPR, ABAW Workshop 2024"; pp. 4636–4645.
- **Caveat:** the 9.15 GB JSON was not opened, so per-frame data inside it cannot be ruled out. Even so, no raw video or frames were found, which is what the thesis needs.
- **Supports:** "The public release of CMOSE contains features already extracted from the video, such as facial action units, but not the video itself."

## CASED (`sharma2026cased`)
- **Read:** https://zenodo.org/records/19322996 (status "Dataset Restricted").
- **Record:**
  - Title: "SMART Challenge Series: Context-Aware Student Engagement Detection".
  - Authors: Gulshan Sharma, Jialin Li, Hanan Salam (NYU Abu Dhabi).
  - Published 30 Mar 2026, v1, DOI 10.5281/zenodo.19322996.
  - Venue: "28th ACM International Conference on Multimodal Interaction (ICMI 2026) Grand Challenges".
- **Content:** raw .mp4 video in two views (`student_only` at 224×224, and a `video_cascade` composite). There are "a total of 8,472 video clips" (4,978 training, 3,494 test), each 10 seconds long, from "online lectures on Artificial Intelligence and Mathematics via Zoom in in-the-wild settings", with "participant-independent training and test splits".
- **Labels:** per clip, `value` (continuous) and `label` (binary, "0 = Engaged, 1 = Disengaged"). The annotation process is not described.
- **Access:** "available only to registered participants of the challenge"; may not be redistributed; "Any publication or additional research using the dataset after the conclusion of the competition requires prior written approval from the dataset authors."
- **Hidden labels:** "The evaluation labels are hidden and held securely on Codabench."
- **Participants:** the number is not stated.
- **Supports:** the CASED row in Table 2.1 and the §2.2 sentence.
- [Policy: a dataset record for an ICMI 2026 grand challenge, cited only to explain why the dataset is not used.]

## EngageWild (`kaur2018`)
- **Read:** https://arxiv.org/abs/1804.00858 and https://arxiv.org/html/1804.00858v4 (full text through §4).
- **Recordings:** "195 videos from 78 subjects", "about 16.5 hours"; each video is "approximately 5 minutes long"; 640×480 at 30 fps.
- **Labels:** four levels, one per whole video; five annotators; averaged and rounded.
- **Split:** "Train dataset has 147 and test dataset has 48 videos", subject-independent.
- **Conflict:** a DeepAI summary of an earlier version gives 102 videos from 75 subjects. The v4 text is used.
- **Supports:** "EngageWild gives one label to each video of about five minutes, and its test set has 48 videos."

## EmotiW 2018 engagement sub-challenge (context only; not cited)
- **Read:** https://arxiv.org/html/1808.07773v1 (the engagement section).
- 149 training, 48 validation and 67 test videos, with labels in [0, 1], scored by MSE. Whether the test labels were released is not stated.

## RAER (`zhao2025`)
- **Read:** https://zgsfer.github.io/RAER (the project page), plus the paper already in the bib (ICCV 2025).
- **Access:** by application, for non-commercial research only.
- **Labels:** five academic emotions, with distraction against the other four as the binary task. This is already described in §2.2 from the paper.
