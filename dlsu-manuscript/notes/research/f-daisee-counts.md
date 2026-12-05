# DAiSEE partition counts (2 Dec 2026)

This is the source for Table 4.3 (`tab:daisee`), §1.3, §4.2.2 and §5.2.3. The counts come from the local copy at `C:\Users\PC\Desktop\dlsu-thesis\Datasets\DAiSEE`. Only these were read: `README.txt`, `DataSet/{Train,Validation,Test}.txt`, the participant folder names, and `Labels/{Train,Validation,Test}Labels.csv`. **No video was opened.**

The scripts are in the session scratchpad: `scripts/daisee_counts.py` and `scripts/daisee_test_check.py`.

| Split | Participant folders | Clips listed (.txt) | Clips labeled | Level 0 / 1 / 2 / 3 | Neg. t=1 | Neg. t=2 | Neg. t=3 |
|---|---|---|---|---|---|---|---|
| Train | 70 | 5,482 | 5,358 | 34 / 213 / 2,617 / 2,494 | 34 (0.6%) | 247 (4.6%) | 2,864 (53.5%) |
| Validation | 22 | 1,720 | 1,429 | 23 / 143 / 813 / 450 | 23 (1.6%) | 166 (11.6%) | 979 (68.5%) |
| Test | 21 | 1,866 | 1,784 | 4 / 84 / 882 / 814 | 4 (0.2%) | 88 (4.9%) | 970 (54.4%) |

**Notes:**
- No participant folder appears in two splits, so the partition is subject-independent. There are 113 folders in total; Gupta et al. report 112.
- The listed clips total 9,068, matching the paper. Of them, 497 have no labels (124 train, 291 validation, 82 test).
- **Quirk:** `TestLabels.csv` has 3,213 rows. Its 1,429 extra rows are exactly the validation clips, with identical labels. Test clips must therefore be taken from `Test.txt` ∩ `TestLabels.csv` (1,784). The pipeline code must do the same.
- Clip files are mixed `.avi` and `.mp4` (Train has 506 `.mp4`; Test has 146 among the label IDs).
- §2.2 quotes the paper's level counts for all 9,068 clips (61 very low, 459 low). The labeled split files give 61 and 440. The difference is in the low level and probably comes from the 497 unlabeled clips. The paper's figures are kept, since they are cited as the paper's.
- `AllLabels.csv` (8,925 unique IDs) does not cover all labeled split clips, so it is not used.
