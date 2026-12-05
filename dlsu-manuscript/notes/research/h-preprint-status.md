# Publication status of four cited preprints (checked 2026-12-04)

## Summary

- None of the four preprints has a peer-reviewed version that I could find. No bib entry needs replacing. Keep all four labeled as preprints.
- `brkic2025` (arXiv 2509.14769): the arXiv page lists no journal-ref and no comments. It is at v2 (16 Mar 2026), still unpublished. The manuscript claim holds (see below).
- `goyal2026` (arXiv 2606.21861): v1 only (20 Jun 2026). The arXiv page says it is a non-archival paper at the CV4Edu Workshop, CVPR 2026, so it has no proceedings version. All three numbers (kappa, 85-100%, 32 points) match the abstract.
- `vedernikov2025` (arXiv 2511.14749): v1 only, no journal-ref. The +1.21% in three of six feature settings matches the abstract.
- `wang2025vlm` (arXiv 2506.10334): v1 only, no journal-ref. The manuscript claim matches the text.
- Caution on goyal2026: the paper also reports a 53 pp swing for CLIP on a second dataset (SCB), and a 32.3 pp swing for LLaVA on DAiSEE. The manuscript's "up to 32 points" holds for DAiSEE and matches the abstract wording. If the sentence is not restricted to DAiSEE, the 53 pp SCB figure may be raised.
- Caution on the Vedernikov search: a snippet of an author profile hinted at a WIREs Data Mining and Knowledge Discovery item dated 28 Apr 2026. I could not tie it to this paper (two searches found nothing). Treat it as unconfirmed and do not cite it.
- Limits: Crossref queries returned unrelated hits (one 429 error, then no matching titles). Semantic Scholar returned 429. dblp was blocked (Anubis access denied). Absence of a published version is therefore based on the arXiv records plus web searches, not a full index check.

## Where each key is cited and what the manuscript claims

- `wang2025vlm`, chapter_2.tex line 137: "In a preprint, \citeA{wang2025vlm} applied two open models zero-shot to 5,000 images of students' faces in online learning. Both recognized happy expressions well but largely failed to detect distraction." Table row line 128 says "Distracted expressions largely missed".
- `goyal2026`, line 137: "Another preprint \cite{goyal2026} tested five models zero-shot on DAiSEE clips." The same line continues with GPT-4o declining 98% of reasoning requests. The kappa, 85-100% and 32-point figures are in the long line 137 (not shown by Grep as a whole). Table row line 129: "Near-chance agreement for individual students".
- `vedernikov2025`, line 137: "\citeA{vedernikov2025}, also in a preprint, used a VLM ... judged which EngageNet labels were reliable, and training conventional models on the more reliable clips first improved accuracy by up to 1[.21%...]". Table row line 130.
- `brkic2025`, line 149: "A benchmark of small VLMs, available as a preprint, found that their measured performance depended on the frame sampling strategy and that the best strategy differed between datasets and tasks \cite{brkic2025}." Also line 219 and chapter_1.tex line 96.

## Sources table

| key | authors | year | title | venue | URL / DOI | policy check | supports |
|---|---|---|---|---|---|---|---|
| brkic2025 | Brkic, Filali Razzouki, Tevissen, Guetari, El Yacoubi | 2025 (v2 2026) | Frame Sampling Strategies Matter: A Benchmark for small vision language models | arXiv preprint cs.CV | https://arxiv.org/abs/2509.14769 ; 10.48550/arXiv.2509.14769 | PREPRINT; published version searched, none found | frame-sampling dependence |
| goyal2026 | Goyal, Shah, Rao | 2026 | Zero-Shot Vision-Language Models for Classroom Engagement Recognition: A Benchmark Study of Prompt Sensitivity and Cross-Dataset Generalization | arXiv preprint; non-archival CV4Edu Workshop at CVPR 2026 | https://arxiv.org/abs/2606.21861 ; 10.48550/arXiv.2606.21861 | PREPRINT (non-archival workshop); published version searched, none found | zero-shot VLM failure on DAiSEE |
| vedernikov2025 | Vedernikov, Kumar, Chen, Seppanen, Li | 2025 | Vision Large Language Models Are Good Noise Handlers in Engagement Analysis | arXiv preprint cs.CV | https://arxiv.org/abs/2511.14749 ; 10.48550/arXiv.2511.14749 | PREPRINT; published version searched, none found | VLM label reliability on EngageNet |
| wang2025vlm | Wang, Yang, Chen | 2025 | Using Vision Language Models to Detect Students' Academic Emotion through Facial Expressions | arXiv preprint cs.CV | https://arxiv.org/abs/2506.10334 ; 10.48550/arXiv.2506.10334 | PREPRINT; published version searched, none found | zero-shot VLM on student faces |

## Details per source

### brkic2025
- Status: arXiv abstract page lists "Journal-ref: Not listed", comments none. v1 18 Sep 2025, v2 16 Mar 2026. Web search found no journal or proceedings version (a later arXiv paper, 2605.31029, only cites it).
- Content (arXiv HTML v2): four small VLMs (Qwen2.5-VL-3B, Ovis2-2B, InternVL3-2B, SmolVLM2-2.2B) on VideoMME and MVBench, four strategies (single frame, uniform FPS, MaxInfo, CSTA).
- Claim check: holds. Abstract: "performances is jointly determined by the model's visual representation capacity and the frame-sampling strategy". Abstract: "highlight both data-specific and task-specific behaviors of SVLMs". Section 4 text: "On VideoMME, uniform-FPS sampling is best for every model." and "By contrast, on MVBench, the optimal strategy is model-specific." (Qwen2.5 best with MaxInfo, InternVL3 with CSTA, Ovis2 and SmolVLM2 with FPS, per the fetched summary of Table 1.) Task level (VideoMME, Qwen2.5 only): CSTA led on temporal perception and action recognition, MaxInfo slightly better on temporal reasoning and information synopsis. Note: the task-level breakdown is for one model, so "differed between ... tasks" is supported but narrowly.
- Note: the fetched text of the SmolVLM2 MVBench figure was inconsistent (51.5 vs 51.0); I do not use those numbers.

### goyal2026
- Status: arXiv v1 (20 Jun 2026). Comments: "11 pages, 6 figures" and a non-archival CV4Edu Workshop note at CVPR 2026 (from the fetched abs page). A CV4Edu poster PDF exists (cv4edu.github.io/posters/VLM_Engagement_Poster.pdf) but is not a publication. No journal-ref.
- Claim check (arXiv HTML abstract, read directly): "Cohen's kappa never exceeding 0.10 on DAiSEE" (matches); "models assign 85-100% of predictions to a single engagement level" (matches); "accuracy swings of up to 32 percentage points on identical images depending solely on prompt phrasing" (matches). Section 4.3: "a 32.3 pp accuracy swing on DAiSEE" (LLaVA) and "On SCB the effect is even more pronounced for CLIP (53 pp swing from P1 to P3)". The poster summary seen in search also mentions 53 pp, so the abstract's 32 refers to DAiSEE only. Also in the abstract: five models (CLIP, BLIP-VQA, GPT-4o, LLaVA-1.5-7B, Qwen2.5VL-7B-Instruct), 300 DAiSEE test clips; "GPT-4o's safety filters reject 98% of chain-of-thought requests involving individual student faces" (matches the manuscript's 98%).
- Caution: the manuscript says "tested five models zero-shot on DAiSEE clips". The paper also tests the SCB scene dataset. Not an error, but the abstract's kappa of about 0.60 on SCB is the contrast to individual students.

### vedernikov2025
- Status: arXiv v1 only (18 Nov 2025), no journal-ref, no comments. Searches found no confirmed published version. An unverified snippet about WIREs DMKD (28 Apr 2026) was not tied to this paper.
- Claim check (arXiv HTML v1, read directly): abstract: "surpasses prior state of the art across engagement benchmarks such as EngageNet (three of six feature settings, maximum improvement of +1.21%)". Table 4 (Sec. 6.2): HP+AU, TCCT-Net 65.08 to 66.29 (+1.21). Section 6.1: "maximum of +1.21% on EngageNet accuracy". The six settings are EngageNet feature settings (EG, HP, AU and their combinations); three improved. Matches. Only the first 100,000 of 121,616 characters of the page were read.
- Method (from search summary, consistent with the abstract fragment): VLM checks samples against a behavioral questionnaire to form Accepted and Rejected subsets; two-stage curriculum.

### wang2025vlm
- Status: arXiv v1 only (12 Jun 2025), no journal-ref, no comments. No published version found.
- Claim check (arXiv HTML v1): abstract names Llama-3.2-11B-Vision-Instruct and Qwen2.5-VL-7B-Instruct, 5,000 images, zero-shot. Section 4 text: happy F1 0.92 (Llama) and 0.83 (Qwen); distracted F1 0.04 (Llama) and 0.01 (Qwen). Matches "happy recognized well, distraction largely missed". The abstract says results are preliminary and moderate overall.
- Note: a search summary named the image dataset OLS-FED; a second search could not confirm that name. Not used in the manuscript.

## Suggested BibTeX

No change is suggested. No published version exists, so there is nothing to paste. The existing entries stay as they are. One optional tidy-up to match the verified metadata (not required):

```bibtex
% brkic2025: arXiv title is "Frame Sampling Strategies Matter: A Benchmark for small vision language models" (lowercase "small"); v2 dated 16 Mar 2026. Year 2025 (first submission) is fine.
% brkic2025: arXiv author list spells the last author "Mounim A. El Yacoubi"; the bib matches.
```

If a published version appears later, re-run the search with the title and author names from the table above.

## Could not confirm

- A complete check of Crossref, Semantic Scholar and dblp for all four. Crossref title queries returned no matching records (or a 429 error). Semantic Scholar returned 429 for all four. dblp returned an access-denied page.
- Google Scholar was not accessible. Publisher pages were not searched individually beyond the web-search results.
- The WIREs DMKD (28 Apr 2026) hint for Vedernikov et al.: unverified, no matching record found.
- Vedernikov page text beyond character 100,000 was not read.
- The PDF versions were compressed and unreadable by the fetch tool. The claims were checked on the arXiv HTML versions instead.

## URLs read

- https://arxiv.org/abs/2509.14769 ; https://arxiv.org/html/2509.14769v2
- https://arxiv.org/abs/2506.10334 ; https://arxiv.org/html/2506.10334v1
- https://arxiv.org/abs/2511.14749 ; https://arxiv.org/html/2511.14749v1
- https://arxiv.org/abs/2606.21861 ; https://arxiv.org/html/2606.21861
- arXiv PDFs of the four (unreadable, metadata only)
- Crossref API queries (no matches); Semantic Scholar API (429); dblp search (access denied)
- Web searches on each title and author set (result pages only, including the CV4Edu poster listing, not opened)
- Local: dlsu-manuscript/myreferences.bib (lines 171-176, 592-614); chapter_2.tex lines 128-130, 137, 149, 219 (via Grep); chapter_1.tex line 96
