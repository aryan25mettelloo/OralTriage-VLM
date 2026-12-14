# OralTriage-VLM — final project report

## Project

**Project C: Zero-Shot Learning — Zero-Shot Triage of Oral Cavity Photographs Using
Vision-Language Models and Clinically Informed Text Prompts**

## Abstract

We asked how far pretrained vision–language models get on four-class triage of smartphone oral
photographs (Healthy, Variation from normal, OPMD, Oral cancer) with no task-specific training,
and whether their scores are useful for ordering an expert's review queue. CLIP and BiomedCLIP
were evaluated with three prompt strategies on all 2,469 SMART-OM images, and compared with
linear probes and 1/5/10-shot probes evaluated out-of-fold under patient-grouped
cross-validation. The best zero-shot balanced accuracy was **0.463**
(biomedclip_llm_reviewed; chance 0.250), against **0.705** for the fully supervised
BiomedCLIP probe. CLIP zero-shot was close to chance. Zero-shot argmax labels are therefore not
reliable annotations, but the ranking is more useful than the labels: ordering images by the
BiomedCLIP score for OPMD + cancer (biomedclip_descriptive_ensemble) put **67%**
of OPMD/cancer images and **19 of
20** oral-cancer images in the first 20% of the queue (AUROC
0.853). That is comparable to a 10-shot supervised probe and is available
from day one, before any expert labels exist.

## Research question and methods

**Question:** How far does zero-shot get, and are its scores useful for triage in an
expert-in-the-loop annotation workflow?

- **Models:** CLIP ViT-B/32 (`openai/clip-vit-base-patch32`) and BiomedCLIP
  (`microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224`). Image embeddings are computed once
  per model and cached, so every experiment uses identical frozen features.
- **Prompt strategies:** (1) class names; (2) descriptive ensembles written from clinical lesion
  descriptions (e.g. “a white patch on the oral mucosa suggestive of leukoplakia”, “an ulcerated
  lesion with irregular margins”), averaged per class in embedding space; (3) LLM-drafted
  prompts, edited for clinical plausibility. Prompts are listed in `src/prompt_engineering.py`
  and were fixed before evaluation.
- **Label-free prior correction (ablation):** each class's mean logit over the unlabelled image
  pool is subtracted. No labels are used, so this remains zero-shot.
- **Supervised baseline:** class-balanced multinomial logistic regression on frozen image
  embeddings (CLIP and BiomedCLIP). The regularisation strength C is chosen by an inner 3-fold
  patient-grouped CV on the training folds only (chosen C for BiomedCLIP per fold: [1.0, 1.0, 1.0, 10.0, 1.0]).
- **Few-shot:** K = 1, 5, 10 labelled images per class, drawn only from the training folds;
  10 independent draws per K, reported as mean ± sd. The table shows the median draw.
- **Evaluation protocol:** zero-shot methods involve no training, so they are scored on every
  image. Probes are scored **out-of-fold** with 5-fold `StratifiedGroupKFold` by patient: every
  image is predicted by a model that never saw that patient. All methods are therefore compared
  on the same 2,469 images, and all 20 oral-cancer images contribute to cancer recall (a single
  15% test split contained only three, which made cancer recall jump between 0/33/67/100%).
- **Metrics:** balanced accuracy, macro-F1, per-class recall, confusion matrices and macro
  one-vs-rest AUROC. 95% intervals come from a **patient-level** bootstrap (1000 resamples of whole
  patients), because images of the same patient are correlated.
- **Triage metrics:**
  - *Error ranking:* images are queued least-confident first. We report the AUROC of
    (1 − confidence) for separating wrong from right predictions (0.5 = useless), and the share of
    all errors found in the first 10% of the queue (a random queue finds 10%). Margin and entropy
    are also in `experiment_results.json`.
  - *Suspicion ranking:* images are queued by P(OPMD) + P(cancer). This asks whether high-risk
    images reach the expert first, which matters even when the four-way label is wrong.
- Scores are relative similarities, not calibrated clinical probabilities.

## Dataset

SMART-OM (Madan Kumar et al., *Scientific Data* 2026), original unannotated photographs only:

| Class | Images |
|---|---:|
| Healthy | 2,145 |
| Variations from Normal | 179 |
| Oral Potentially Malignant Disorders | 125 |
| Oral Cancer | 20 |

Patient groups were inferred from filename prefixes (**321 groups**; the publication reports
**331 subjects**). The fold audit (`outputs/reports/cv_report.json`) found zero group overlap
between training and evaluation folds. Because the ID mapping has not been reconciled with source
metadata, this is a *filename-inferred* patient grouping.

## Results

### Classification

Per-class recall order: Healthy / Variation / OPMD / Cancer. Balanced accuracy shown with 95%
patient-bootstrap CI.

| Experiment | Balanced accuracy [95% CI] | Macro-F1 | Per-class recall |
|---|---|---:|---|
| clip_class_names | 0.319 [0.305, 0.341] | 0.101 | 19% / 14% / 0% / 95% |
| clip_descriptive_ensemble | 0.274 [0.246, 0.322] | 0.270 | 96% / 3% / 0% / 10% |
| clip_llm_reviewed | 0.232 [0.160, 0.279] | 0.195 | 62% / 0% / 1% / 30% |
| biomedclip_class_names | 0.427 [0.370, 0.485] | 0.308 | 75% / 11% / 10% / 75% |
| biomedclip_descriptive_ensemble | 0.453 [0.340, 0.504] | 0.373 | 61% / 14% / 66% / 40% |
| biomedclip_llm_reviewed | 0.463 [0.402, 0.538] | 0.286 | 48% / 7% / 85% / 45% |
| clip_linear_probe | 0.660 [0.616, 0.743] | 0.446 | 75% / 39% / 75% / 75% |
| clip_linear_probe_1shot | 0.388 [0.328, 0.476] (mean 0.364 ± 0.034 over draws) | 0.209 | 35% / 34% / 32% / 55% |
| clip_linear_probe_5shot | 0.488 [0.437, 0.591] (mean 0.494 ± 0.040 over draws) | 0.268 | 44% / 35% / 56% / 60% |
| clip_linear_probe_10shot | 0.543 [0.484, 0.607] (mean 0.544 ± 0.019 over draws) | 0.292 | 50% / 27% / 65% / 75% |
| biomedclip_linear_probe | 0.705 [0.620, 0.751] | 0.523 | 77% / 47% / 73% / 85% |
| biomedclip_linear_probe_1shot | 0.448 [0.374, 0.512] (mean 0.429 ± 0.055 over draws) | 0.245 | 43% / 45% / 31% / 60% |
| biomedclip_linear_probe_5shot | 0.559 [0.481, 0.608] (mean 0.560 ± 0.024 over draws) | 0.335 | 55% / 31% / 57% / 80% |
| biomedclip_linear_probe_10shot | 0.605 [0.510, 0.651] (mean 0.604 ± 0.025 over draws) | 0.405 | 62% / 31% / 63% / 85% |

![Balanced accuracy comparison](../figures/balanced_accuracy_comparison.png)

Findings:

1. **BiomedCLIP is clearly better than CLIP zero-shot.** CLIP zero-shot balanced accuracy is
   0.232–0.319, around chance (0.250). BiomedCLIP reaches
   0.427–0.463.
   Biomedical pretraining matters for this domain.
2. **Prompt wording changes behaviour more than accuracy.** Prompt strategies move predictions
   between classes. For example, CLIP with descriptive prompts labels 96%
   of Healthy images correctly but almost nothing else. For BiomedCLIP, the three strategies'
   confidence intervals overlap, so no strategy is clearly best. Clinically descriptive and
   LLM-drafted prompts did not reliably beat plain class names.
3. **Zero-shot is not good enough to annotate four classes unattended.** The best zero-shot model
   is roughly level with a 1-shot BiomedCLIP probe (0.429
   mean over draws) and well below the 10-shot (0.604)
   and full (0.705) probes. Zero-shot is worth about one labelled
   image per class. *Variation from normal* is the lowest-recall class for the full and 5/10-shot
   probes; it is visually close to Healthy.
4. **Label-free prior correction did not help** (change in balanced accuracy:
   -0.110 to +0.045). It spreads predictions across classes, but
   the bias it removes is partly correct given the 87% Healthy prevalence, and it weakens the
   confidence signal for error ranking. This is reported as a negative result; full numbers are in
   `outputs/reports/results_summary.md`.

### Triage: are the scores useful for ordering expert review?

| Experiment | Error AUROC | Errors in first 10% | Suspicious AUROC | OPMD+cancer in first 20% | Cancer in first 20% |
|---|---:|---:|---:|---:|---:|
| clip_class_names | 0.404 | 10% | 0.532 | 25% | 65% |
| clip_descriptive_ensemble | 0.643 | 24% | 0.542 | 26% | 70% |
| clip_llm_reviewed | 0.575 | 13% | 0.335 | 6% | 40% |
| biomedclip_class_names | 0.642 | 14% | 0.766 | 52% | 90% |
| biomedclip_descriptive_ensemble | 0.676 | 15% | 0.853 | 67% | 95% |
| biomedclip_llm_reviewed | 0.539 | 11% | 0.828 | 63% | 85% |
| clip_linear_probe | 0.781 | 21% | 0.898 | 81% | 80% |
| biomedclip_linear_probe | 0.804 | 23% | 0.916 | 84% | 90% |
| clip_linear_probe_10shot | 0.641 | 13% | 0.804 | 59% | 75% |
| biomedclip_linear_probe_10shot | 0.743 | 16% | 0.852 | 70% | 80% |

![Suspicion review curves](../figures/suspicion_review_curves.png)

![Error review curves](../figures/error_review_curves.png)

Findings:

1. **Suspicion ranking is the most useful zero-shot output.** With biomedclip_descriptive_ensemble, reviewing the 20%
   of images with the highest OPMD + cancer score finds 67%
   of all OPMD/cancer images (random order: 20%) and 95%
   of oral cancers. This is close to the 10-shot BiomedCLIP probe
   (70%) without any labels. For annotation, this means
   experts can label the high-risk minority classes first.
2. **Confidence is a weak error detector for zero-shot models.** Error-detection AUROC is
   0.40–0.68 for zero-shot, against 0.78–0.80
   for the supervised probes. Below 0.5 (CLIP with class names), a model is *most*
   confident when it is wrong, so “review the least-confident first” must be validated before use.
3. **A bad prompt can invert triage.** clip_llm_reviewed has a suspicious-class AUROC of
   0.335, worse than random. It would push
   high-risk images to the *end* of the queue. Prompt sets need checking on a small labelled
   sample before deployment.

**Correction to an earlier version.** The first version of the error-ranking analysis sorted
images by *highest* confidence first and measured the first 10 images rather than 10% of them.
It therefore reported that errors were not concentrated at the top of the queue. The corrected
analysis queues least-confident first, as a review tool would, and is covered by unit tests
(`tests/test_triage_ranking.py`).

## Implications for an expert-in-the-loop annotation tool

- **Day 0 (no labels):** use BiomedCLIP with descriptive prompts to order the queue by suspicion
  score, not to pre-fill labels. High-risk images reach experts early.
- **After ~10 labels per class:** switch to a few-shot probe on the same frozen features. It
  costs seconds to train and improves both labels and error ranking.
- **With full labels:** the linear probe gives the best ranking and error detection, but OPMD
  vs. Variation remains difficult.

## Limitations

- Only 20 oral-cancer images from 10 patient groups: cancer-specific figures (e.g. 19/20) rest on
  very few patients and have wide intervals.
- Patient groups are filename-inferred (321 vs 331 reported subjects); no institution-held-out
  evaluation, so external generalisation is untested.
- The three prompt sets were not independently reviewed by a clinician; the LLM-drafted set is
  exploratory. Comparing six configurations on the same data and highlighting the best
  invites optimistic selection; the CIs should be read with this in mind.
- Single seed for fold assignment; few-shot variance across draws is reported, fold variance is not.
- Localisation (Grounding DINO + SAM) is implemented in `src/localization.py` but was not
  evaluated quantitatively: SMART-OM polygons were not converted to masks, and the Sri Lankan
  dataset was not accessible.
- SMART-OM's Figshare metadata does not specify a licence. Confirm terms with the authors or
  course team before redistributing data or derived results.
- This is a research prototype, not a screening or diagnostic system.

## Reproducibility and artifacts

```powershell
python main.py --mode all                 # SMART-OM.zip auto-detected in data/raw
python scripts\generate_final_report.py
python scripts\generate_presentation.py
pytest -q
```

- Summary table (every experiment): `outputs/reports/results_summary.md`, `outputs/metrics/summary.csv`
- Full metrics: `outputs/metrics/experiment_results.json`
- Per-image predictions with all class scores: `outputs/predictions/`
- Figures: `outputs/figures/`
- Fold audit: `outputs/reports/cv_report.json`
- Dashboard: `streamlit run app/streamlit_app.py`

## Citation

P. D. Madan Kumar et al., “A Smartphone-based Comprehensive Dataset of Annotated Oral
Cavity Images for Enhanced Oral Disease Diagnosis,” *Scientific Data* 13 (2026),
doi: [10.1038/s41597-026-06954-5](https://doi.org/10.1038/s41597-026-06954-5).
SMART-OM data record: [10.6084/m9.figshare.31341790.v1](https://doi.org/10.6084/m9.figshare.31341790.v1).
