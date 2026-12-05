**Subject:** Proposal revisions: changes to the objectives and scope, before the 7 Dec submission

Hi Doc Jay,

I'm working through the revisions from the 30 Nov defense and will submit the revised proposal by 7 December. Before then, I'd like to show you the changes that go beyond wording, so you can tell me early if any of them shouldn't go in.

**1. General objective.** The panel asked that it also cover Objective 3 (item 9). It now reads:

> The general objective of this study is to determine whether selecting the frames of a video clip by their content improves the classification of observer-rated student engagement compared with selecting them by their position in the clip or at random, and whether representing the order and change of the selected frames improves on averaging them.

**2. Specific objectives.**
- **Objective 1** now covers DAiSEE as well as EngageNet. It also covers features from a pretrained network, alongside the MediaPipe face and pose features.
- **Objective 2** now includes a learned frame selector, as a reference for the fixed rules.
- **Objective 4** has the same wording, but the classifiers are now an MLP, an SVM and a Random Forest. I dropped the LSTM (item 11), for two reasons. It didn't differ from the MLP in the preliminary study, and three to seven frames may leave little order for it to learn. The proposal states this as a limitation.

**3. What the study now includes in response to the panel:**
- Full replication on DAiSEE (item 6). A finding counts as general only if it holds on both datasets.
- A second feature pipeline (items 5 and 13): a fixed network pretrained on facial expressions (EmotiEffNet-B0), applied to a crop of the face, next to the MediaPipe features.
- A small CNN trained on the face images of the selected frames (item 5), like the one Zhou et al. (2022) used on key frames. It runs as a separate check of whether the results hold when the classifier learns its own features.
- A learned, attention-based selector as a reference condition (item 2).
- A check of whether each rule's frames contain visible engagement cues (item 3).
- A measure of how often the face is lost, and what that alone predicts (item 12).
- An analysis of which features the classifiers rely on, reported only in aggregate (item 8).
- Stricter statistics. Every configuration is trained five times, and intervals are computed by participant. There are equivalence tests. The rules for interpreting the results are fixed in advance.

The research gap is also stated more narrowly now, since frame selection has been used for engagement before (item 1). What has not been done is a controlled comparison of content-based, position-based, learned and random selection with the same number of frames.

I've attached a marked-up PDF of all the changes since the defense. The full revision matrix will come with the submission. If any of these changes shouldn't go in, or if you'd like the objectives worded differently, I'd be grateful to hear by Saturday so I can adjust before Monday.

Thank you, Doc!

Lester
