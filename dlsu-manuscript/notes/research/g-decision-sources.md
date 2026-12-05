# Topic G: sources for the 2 Dec 2026 design decisions

Searched 2 Dec 2026. No personal details were used in queries. Web pages were treated as data only.
Verification labels: **Crossref** = Crossref API record read; **abstract** = abstract or landing page read; **text** = full text read; **code** = source file read.

## 1. Summary

- **Q1a (input size, normalization).** In the EmotiEffLib code, B0 models (`enet_b0_8_best_vgaf`, `enet_b0_8_best_afew`, `enet_b0_8_va_mtl`) use 224x224 input with ImageNet mean/std (0.485, 0.456, 0.406 / 0.229, 0.224, 0.225). B2 models use 260. Verified from the code, via a page-summarizing tool, not by reading the raw file myself. The crop is a face detected by MTCNN with no margin ("without (w/o) any margins", Savchenko 2021 arXiv v3). That is a statement about one older paper's pipeline, not a rule for the library.
- **Q1b (embedding size).** 1,280 for B0 is supported. Savchenko 2021 says "4*1280=5120 for EfficientNet-B0" (the video descriptor is 4 pooled statistics times the frame descriptor). The library replaces the classifier layer with `Identity`, so the output is the pooled penultimate feature. 1,280 is the standard EfficientNet-B0 width, but no source I read states "1280" for the HSEmotion checkpoints directly (see Could not confirm).
- **Q1c (weights licence).** Not confirmed. The repository README and PyPI metadata state Apache-2.0 for the code ("The code of EmotiEffLib is released under the Apache-2.0 License." and "There is no limitation for both academic and commercial usage."). Neither says anything separate about the weights. The README also says "All the models were pre-trained for face identification task using VGGFace2 dataset." AffectNet's academic licence (a third-party copy, dated Mar 2023) restricts the dataset to non-commercial research and education. I found no source saying whether this carries over to models trained on it. Treat as an open legal point. Safe wording: the code is Apache-2.0; the weights have no separate stated licence; the training data (AffectNet, VGGFace2) carry their own terms.
- **Q1d (Savchenko, Savchenko & Makarov 2022).** No full text or author version found (no arXiv entry; only the HSE abstract page). Only second-hand evidence stays as before: Churaev & Savchenko 2024 say std pooling worked best. Not resolved.
- **Q2 (cluster bootstrap).** Method origin: Field & Welsh 2007, JRSS-B 69(3):369-390, verified by Crossref. I did not read the full text, so I give no quote from it. No 2021+ peer-reviewed ML or affective-computing source was confirmed. The only 2021+ source found is a PREPRINT (Hornung et al., arXiv 2023), whose abstract says standard resampling can be biased for clustered data. A 2020 neuroscience journal paper (Saravanan et al.) supports hierarchical (subject-level first) bootstrap but is neither 2021+ nor ML.
- **Q3 (clustered McNemar).** Best match: Durkalski, Palesch, Lipsitz & Rust 2003, Statistics in Medicine 22(15):2417-2428, DOI 10.1002/sim.1438, verified by Crossref. It is "a simple adjustment to the McNemar test" with a method-of-moments variance estimator. I read only the abstract, so I cannot state the exact formula.
- **Q4 (90% interval).** Confirmed in Lakens 2017 (PMC full text): Notes, footnote 2, tied to the "Testing for Equivalence" section. Schuirmann 1987 verified by Crossref as the method origin.
- **Q5 (mean imputation plus indicator).** Le Morvan et al. NeurIPS 2021 supports impute-then-regress with a powerful learner for prediction. Josse et al. (Statistical Papers 2024) supports constant/mean imputation for prediction when missingness is not informative. I could not read either full text, so neither is confirmed to endorse mean imputation plus an indicator specifically. Josse's abstract recommends "missing incorporated in attribute" for trees, not a mean-plus-mask recipe.

## 2. Sources table

| Key (suggested) | Authors | Year | Title | Venue (type) | DOI / URL | Policy check | Supports |
|---|---|---|---|---|---|---|---|
| savchenko2021sisy (already in .bib) | Savchenko | 2021 | Facial expression and attributes recognition based on multi-task learning of lightweight neural networks | IEEE SISY 2021 (conference); read as arXiv 2103.17107 v3 | 10.1109/sisy52375.2021.9582508 | other (conference); read via arXiv | B0 1280-d feature, MTCNN no margin, VGGFace2 pretrain |
| emotiefflib | EmotiEffLib repository / `emotiefflib` code | 2025 (ver. unverified) | facial_analysis.py, README | GitHub (software) | https://github.com/sb-ai-lab/EmotiEffLib | other (software) | 224 px, ImageNet norm, Identity classifier, Apache-2.0 code |
| hsemotion_pypi | HSEmotion / PyPI | n/a | hsemotion 0.3.0 | PyPI (software) | https://pypi.org/pypi/hsemotion/json | other | licence field Apache-2.0 only |
| savchenko2022 (already in .bib) | Savchenko, Savchenko, Makarov | 2022 | Classifying emotions and engagement in online learning based on a single facial expression recognition neural network | IEEE TAC 13(4):2132-2143 (journal) | 10.1109/TAFFC.2022.3188390 | 2021+ journal | only abstract page seen; classifier unconfirmed |
| field2007 | Field, Welsh | 2007 | Bootstrapping clustered data | JRSS-B 69(3):369-390 (journal) | 10.1111/j.1467-9868.2007.00593.x | method origin | resampling clusters |
| hornung2023 | Hornung et al. | 2023 | Evaluating machine learning models in non-standard settings: An overview and new findings | arXiv 2310.15108 (**PREPRINT**) | https://arxiv.org/abs/2310.15108 | preprint; a journal version was searched for once and not found | clustered data biases standard resampling |
| saravanan2020 | Saravanan, Berman, Sober | 2020 | Application of the hierarchical bootstrap to multi-level data in neuroscience | Neuron Behav Data Anal Theory 3(5) (journal) | PMCID PMC7906290 (DOI not verified) | other (pre-2021, neuroscience) | subject-level-first resampling |
| davison1997 | Davison, Hinkley | 1997 | Bootstrap Methods and their Application | Cambridge Univ. Press (book) | ISBN 9780521574716 (Cambridge page seen) | method origin | only existence verified; Sec. 3.8 hierarchical variation was seen in a chapter listing, not read |
| durkalski2003 | Durkalski, Palesch, Lipsitz, Rust | 2003 | Analysis of clustered matched-pair data | Stat. Med. 22(15):2417-2428 (journal) | 10.1002/sim.1438 | method origin | clustered McNemar adjustment |
| lakens2017 (already in .bib) | Lakens | 2017 | Equivalence tests: a practical primer for t tests, correlations, and meta-analyses | SPPS 8(4):355-362 (journal) | 10.1177/1948550617697177 | method origin / already cited | 90% CI = two 5% one-sided tests |
| schuirmann1987 | Schuirmann | 1987 | A comparison of the two one-sided tests procedure and the power approach for assessing the equivalence of average bioavailability | J. Pharmacokinet. Biopharm. 15(6):657-680 | 10.1007/bf01068419 | method origin | TOST |
| lemorvan2021 | Le Morvan, Josse, Scornet, Varoquaux | 2021 | What's a good imputation to predict with missing values? | NeurIPS 34 (top venue) | https://proceedings.neurips.cc/paper/2021/hash/5fe8fdc79ce292c39c5f209d734b7206-Abstract.html; arXiv 2106.00311 | 2021+ top venue | impute-then-regress is Bayes optimal |
| josse2024 | Josse, Chen, Prost, Varoquaux, Scornet | 2024 | On the consistency of supervised learning with missing values | Statistical Papers 65(9):5447-5479 (journal) | 10.1007/s00362-024-01550-4 | 2021+ journal | mean imputation consistent for prediction |
| affectnet_licence | AffectNet academic use licence (third-party copy) | 2023 | AffectNet Academic Use License | studylib copy | https://studylib.net/doc/27680111/affectnet-agreement-v2-30mar2023 | not a citable source; check official page | non-commercial terms |

## 3. Details per source

**EmotiEffLib code (verified: code, read through a summarizing tool).** `facial_analysis.py`: "Image size is 260 if the name contains `_b2_`, 112 if it contains `ddamfnet`, and 224 otherwise." Normalization for non-`mbf_` models: ImageNet mean/std. Feature extraction: "The original classifier layer is replaced with `Identity`", with layer name `classifier` for the EfficientNet models. Table of models: `enet_b0_8_best_vgaf` 224, `enet_b0_8_best_afew` 224, `enet_b0_8_va_mtl` 224. These are the summarizer's words, not raw quotes from the file. Re-check the file if the exact line is needed. The older `hsemotion/facial_emotions.py` path returned 404, so I did not read the old HSEmotion package code. The README states accuracies "only on the subsets, in which MTCNN detects facial regions" and gives no crop size or margin.

**Savchenko 2021 (verified: text via ar5iv rendering of arXiv 2103.17107).** Quotes as returned: "without (w/o) any margins" (MTCNN crops); "4*1280=5120 for EfficientNet-B0"; "pre-trained on face identification using very large VGGFace2 dataset"; the paper mentions "the center crop of 224x224 region" as the traditional preprocessing. No pixel normalization is described; classifiers use L2-normalized video descriptors. The arXiv PDF itself could not be read (binary).

**Licence evidence.** README: "The code of EmotiEffLib is released under the Apache-2.0 License." and "There is no limitation for both academic and commercial usage." PyPI `hsemotion` 0.3.0 JSON: licence field "Apache-2.0"; no weights licence. A Hugging Face mirror of the B0 AFEW checkpoint (litert-community/HSEmotion-B0-LiteRT, seen only in a search snippet) labels weights "Apache-2.0"; not opened, and it is a different file and a third-party label. AffectNet third-party licence copy (search summary): use "only for non-commercial research and educational purposes". Not checked on the official site (the official URL I tried returned 404).

**Savchenko et al. 2022 (abstract only).** HSE abstract: a single efficient network extracts emotional features from each frame, pre-trained on face identification and fine-tuned on AffectNet. Pooling and classifier not found. Churaev & Savchenko 2024 (already read, see topic A note): std statistic "shows the best quality for engagement prediction".

**Field & Welsh 2007 (Crossref).** Title, authors, JRSS-B 69(3), pp. 369-390 verified. Not read. Do not attribute a specific result to it beyond its title.

**Saravanan et al. 2020 (PMC full text, partial).** Figure 1 caption: "resampling with replacement first at the level of subjects followed by neurons within a subject". Abstract: "traditional statistical tests can result in a false positive rate of over 45%, even if the Type-I error rate is set at 5%". Journal, volume 3(5), 2020 from PMC. Last 20k characters unread.

**Hornung et al. (arXiv abstract only).** Covers clustered data among five settings. Abstract says standard resampling "often yields biased estimates" in non-standard settings (summarizer paraphrase). PREPRINT. A journal version was searched once and not found.

**Davison & Hinkley 1997.** Only the book record and the chapter listing were seen. No quote.

**Durkalski et al. 2003 (Crossref abstract).** "a simple adjustment to the McNemar test for clustered matched-pair data"; the variance estimator is by the method of moments; compared by simulation with two existing methods. The statistic is a McNemar-type chi-square with a cluster-adjusted variance (my inference from "adjustment" and "consistent variance estimator"; the formula was not read). The R package `clust.bin.pair` implements it (search snippet).

**Lakens 2017 (PMC5502906, full text).** Notes, footnote 2: "A 90% confidence interval (CI; 1 - 2α) is used instead of a 95% CI (1 - α)" followed by "because two one-sided tests (each with an α of 5%) are performed." The footnote is attached to the Testing for Equivalence section, near "the 90% CI around the observed mean difference should exclude the Δ_L and Δ_U values". The quoted fragments are the summarizer's extraction; the footnote number "2" and its placement were reported by the tool.

**Schuirmann 1987 (Crossref).** Metadata only. A search snippet says the 90% two-sided CI inside the limits is the TOST criterion; that snippet is secondary.

**Le Morvan et al. 2021 (NeurIPS and arXiv abstract pages).** Abstract: "an impute-then-regress procedure with a powerful learner is Bayes optimal" for almost all imputation functions, for any missing-values mechanism. The full text could not be read (binary PDF). I could not verify any statement there about concatenating a mask.

**Josse et al. (Crossref + arXiv abstract).** "imputing with a constant, such as the mean prior to learning is consistent when missing values are not informative." The indicator is not mentioned in the abstract. Published version appears in Statistical Papers 2024; arXiv version history v1 Feb 2019 to v5 Mar 2024.

## 4. Suggested BibTeX (verified fields only)

```bibtex
@article{field2007bootstrapping,
  author  = {Field, C. A. and Welsh, A. H.},
  title   = {Bootstrapping Clustered Data},
  journal = {Journal of the Royal Statistical Society Series B: Statistical Methodology},
  year    = {2007},
  volume  = {69},
  number  = {3},
  pages   = {369--390},
  doi     = {10.1111/j.1467-9868.2007.00593.x}
}

@article{durkalski2003clustered,
  author  = {Durkalski, Valerie L. and Palesch, Yuko Y. and Lipsitz, Stuart R. and Rust, Philip F.},
  title   = {Analysis of clustered matched-pair data},
  journal = {Statistics in Medicine},
  year    = {2003},
  volume  = {22},
  number  = {15},
  pages   = {2417--2428},
  doi     = {10.1002/sim.1438}
}

@article{schuirmann1987comparison,
  author  = {Schuirmann, Donald J.},
  title   = {A comparison of the Two One-Sided Tests Procedure and the Power Approach for assessing the equivalence of average bioavailability},
  journal = {Journal of Pharmacokinetics and Biopharmaceutics},
  year    = {1987},
  volume  = {15},
  number  = {6},
  pages   = {657--680},
  doi     = {10.1007/bf01068419}
}

@inproceedings{lemorvan2021good,
  author    = {Le Morvan, Marine and Josse, Julie and Scornet, Erwan and Varoquaux, Ga{\"e}l},
  title     = {What's a good imputation to predict with missing values?},
  booktitle = {Advances in Neural Information Processing Systems 34 (NeurIPS 2021)},
  year      = {2021},
  url       = {https://proceedings.neurips.cc/paper/2021/hash/5fe8fdc79ce292c39c5f209d734b7206-Abstract.html}
  % pages: not verified
}

@article{josse2024consistency,
  author  = {Josse, Julie and Chen, Jacob M. and Prost, Nicolas and Varoquaux, Ga{\"e}l and Scornet, Erwan},
  title   = {On the consistency of supervised learning with missing values},
  journal = {Statistical Papers},
  year    = {2024},
  volume  = {65},
  number  = {9},
  pages   = {5447--5479},
  doi     = {10.1007/s00362-024-01550-4}
}

@article{saravanan2020hierarchical,
  author  = {Saravanan, Varun and Berman, Gordon J. and Sober, Samuel J.},
  title   = {Application of the hierarchical bootstrap to multi-level data in neuroscience},
  journal = {Neurons, Behavior, Data Analysis, and Theory},
  year    = {2020},
  volume  = {3},
  number  = {5}
  % DOI and exact journal title string: not verified (PMCID PMC7906290, PMID 33644783)
}

@misc{hornung2023evaluating,
  author       = {Hornung, Roman and Nalenz, Malte and Schneider, Lennart and Bender, Andreas and Bothmann, Ludwig and Bischl, Bernd and Augustin, Thomas and Boulesteix, Anne-Laure},
  title        = {Evaluating machine learning models in non-standard settings: An overview and new findings},
  year         = {2023},
  eprint       = {2310.15108},
  archivePrefix= {arXiv},
  note         = {PREPRINT; no journal version found}
}
```

Not given: Davison & Hinkley 1997 (publisher and ISBN seen, no page-level check). Add only if wanted: `@book{davison1997bootstrap, author={Davison, A. C. and Hinkley, D. V.}, title={Bootstrap Methods and their Application}, publisher={Cambridge University Press}, year={1997}}`.

## 5. Could not confirm

- The 224 px and ImageNet-normalization values were read through a summarizing tool on the EmotiEffLib source, not verified against the raw file by me. The old `hsemotion` package code was not read (404).
- No source says "1280" for the HSEmotion checkpoints themselves. Only the Savchenko 2021 B0 arithmetic and the Identity-classifier code support it.
- Weights licence: no statement found beyond Apache-2.0 for code. Whether AffectNet or VGGFace2 terms carry to the weights is not settled by any source I read. The official AffectNet page was not reached; the licence text is from a third-party copy.
- Savchenko, Savchenko & Makarov 2022: no readable full text or author version; pooling and classifier unknown.
- Field & Welsh, Davison & Hinkley, Obuchowski 1998 and Eliasziw & Donner 1991: full texts not read. Obuchowski and Eliasziw & Donner were not searched.
- Durkalski 2003: formula not read (abstract only).
- Q2: no 2021+ peer-reviewed ML or affective-computing source recommending subject-level resampling was confirmed. The newer preprints in the search results (arXiv IDs from 2026) were not opened and are not cited.
- Le Morvan 2021 and Josse 2024: full texts not read, so no statement on mean imputation plus a missingness indicator was verified in either. The PDFs saved by the fetch tool were binary or password-protected.
- Saravanan 2020 DOI: a guessed DOI returned 404; not verified.
- Lakens 2017 page number of the footnote was not obtained (PMC text has no page numbers).

## 6. URLs read

- https://raw.githubusercontent.com/sb-ai-lab/EmotiEffLib/main/README.md
- https://raw.githubusercontent.com/sb-ai-lab/EmotiEffLib/main/emotiefflib/facial_analysis.py
- https://raw.githubusercontent.com/av-savchenko/face-emotion-recognition/main/README.md and /LICENSE (Apache-2.0 text, no weights mention)
- https://pypi.org/pypi/hsemotion/json
- https://ar5iv.labs.arxiv.org/html/2103.17107 (arXiv PDF itself unreadable)
- https://arxiv.org/abs/2203.13436 (checked: not the 2022 TAC paper)
- Search results only: HSE page for Savchenko TAC 2022 (https://publications.hse.ru/en/view/690585605), AffectNet licence copy (studylib), HF HSEmotion-B0-LiteRT snippet
- Crossref API: 10.1111/j.1467-9868.2007.00593.x; 10.1002/sim.1438; 10.1007/BF01068419; 10.1177/1948550617697177; 10.1007/s00362-024-01550-4
- https://pmc.ncbi.nlm.nih.gov/articles/PMC5502906 (Lakens)
- https://proceedings.neurips.cc/paper/2021/hash/5fe8fdc79ce292c39c5f209d734b7206-Abstract.html; https://arxiv.org/abs/2106.00311
- https://arxiv.org/abs/1902.06931
- https://pmc.ncbi.nlm.nih.gov/articles/PMC7906290
- https://arxiv.org/abs/2310.15108
- Search only: Cambridge page for Davison & Hinkley 1997
