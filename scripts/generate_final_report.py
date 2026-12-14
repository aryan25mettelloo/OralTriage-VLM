from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "outputs" / "metrics" / "experiment_results.json"
OUTPUT = ROOT / "outputs" / "reports" / "final_project_report.md"


LABELS = [
    "Healthy",
    "Variations from Normal",
    "Oral Potentially Malignant Disorders",
    "Oral Cancer",
]
SHORT = {"Healthy": "Healthy", "Variations from Normal": "Variation",
         "Oral Potentially Malignant Disorders": "OPMD", "Oral Cancer": "Cancer"}
MODELS = ("clip", "biomedclip")
STRATEGIES = ("class_names", "descriptive_ensemble", "llm_reviewed")


def _pct(value) -> str:
    return "–" if value is None else f"{value:.0%}"


def _num(value) -> str:
    return "–" if value is None else f"{value:.3f}"


def _ci(metrics: dict) -> str:
    boot = metrics.get("bootstrap", {}).get("balanced_accuracy", {})
    if not boot:
        return f"{metrics['balanced_accuracy']:.3f}"
    return f"{metrics['balanced_accuracy']:.3f} [{boot['lower']:.3f}, {boot['upper']:.3f}]"


def _classification_rows(results: dict, names: list[str]) -> list[str]:
    rows = []
    for name in names:
        metrics = results.get(name)
        if not metrics:
            continue
        recalls = " / ".join(_pct(metrics["per_class"][label]["recall"]) for label in LABELS)
        spread = ""
        if "few_shot_repeats" in metrics:
            rep = metrics["few_shot_repeats"]["balanced_accuracy"]
            spread = f" (mean {rep['mean']:.3f} ± {rep['std']:.3f} over draws)"
        rows.append(f"| {name} | {_ci(metrics)}{spread} | {metrics['macro_f1']:.3f} | {recalls} |")
    return rows


def _triage_rows(results: dict, names: list[str]) -> list[str]:
    rows = []
    for name in names:
        metrics, triage = results.get(name), results.get(f"{name}_triage")
        if not metrics or not triage:
            continue
        signal = triage["signals"]["low_confidence"]
        suspicion = metrics.get("suspicion", {})
        sus = suspicion.get("suspicious", {})
        cancer = suspicion.get("oral_cancer", {})
        rows.append(
            f"| {name} | {_num(signal['error_detection_auroc'])} "
            f"| {_pct(signal['error_recall_at_budget']['10pct'])} "
            f"| {_num(sus.get('auroc'))} | {_pct(sus.get('recall_at_budget', {}).get('20pct'))} "
            f"| {_pct(cancer.get('recall_at_budget', {}).get('20pct'))} |"
        )
    return rows


def generate_smart_om_report(results: dict) -> str:
    zero_shot = [f"{m}_{s}" for m in MODELS for s in STRATEGIES]
    calibrated = [f"{name}_calibrated" for name in zero_shot]
    probes = [f"{m}_linear_probe{suffix}" for m in MODELS for suffix in ("", "_1shot", "_5shot", "_10shot")]
    present = [name for name in zero_shot if name in results]

    best_zs = max(present, key=lambda n: results[n]["balanced_accuracy"])
    clip_zs_range = [results[n]["balanced_accuracy"] for n in present if n.startswith("clip_")]
    best_sus = max(present, key=lambda n: results[n]["suspicion"]["suspicious"]["auroc"] or 0)
    sus = results[best_sus]["suspicion"]
    worst_sus = min(present, key=lambda n: results[n]["suspicion"]["suspicious"]["auroc"] or 1)
    zs_err = [results[f"{n}_triage"]["signals"]["low_confidence"]["error_detection_auroc"] for n in present]
    probe_err = [results[f"{m}_linear_probe_triage"]["signals"]["low_confidence"]["error_detection_auroc"]
                 for m in MODELS if f"{m}_linear_probe_triage" in results]
    calib_delta = [results[f"{n}_calibrated"]["balanced_accuracy"] - results[n]["balanced_accuracy"]
                   for n in present if f"{n}_calibrated" in results]
    bm_probe = results.get("biomedclip_linear_probe", results.get("clip_linear_probe"))
    bm10 = results.get("biomedclip_linear_probe_10shot", {})
    bm1 = results.get("biomedclip_linear_probe_1shot", {})
    chosen_c = bm_probe.get("chosen_C_per_fold", [])
    n_boot = bm_probe.get("bootstrap", {}).get("bootstrap_samples", "?")

    def sus_at(name, key="suspicious", budget="20pct"):
        return results.get(name, {}).get("suspicion", {}).get(key, {}).get("recall_at_budget", {}).get(budget)

    return f"""# OralTriage-VLM — final project report

## Project

**Project C: Zero-Shot Learning — Zero-Shot Triage of Oral Cavity Photographs Using
Vision-Language Models and Clinically Informed Text Prompts**

## Abstract

We asked how far pretrained vision–language models get on four-class triage of smartphone oral
photographs (Healthy, Variation from normal, OPMD, Oral cancer) with no task-specific training,
and whether their scores are useful for ordering an expert's review queue. CLIP and BiomedCLIP
were evaluated with three prompt strategies on all 2,469 SMART-OM images, and compared with
linear probes and 1/5/10-shot probes evaluated out-of-fold under patient-grouped
cross-validation. The best zero-shot balanced accuracy was **{results[best_zs]['balanced_accuracy']:.3f}**
({best_zs}; chance 0.250), against **{bm_probe['balanced_accuracy']:.3f}** for the fully supervised
BiomedCLIP probe. CLIP zero-shot was close to chance. Zero-shot argmax labels are therefore not
reliable annotations, but the ranking is more useful than the labels: ordering images by the
BiomedCLIP score for OPMD + cancer ({best_sus}) put **{_pct(sus['suspicious']['recall_at_budget']['20pct'])}**
of OPMD/cancer images and **{sus['oral_cancer']['recall_at_budget']['20pct'] * sus['oral_cancer']['positives']:.0f} of
{sus['oral_cancer']['positives']}** oral-cancer images in the first 20% of the queue (AUROC
{sus['suspicious']['auroc']:.3f}). That is comparable to a 10-shot supervised probe and is available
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
  patient-grouped CV on the training folds only (chosen C for BiomedCLIP per fold: {chosen_c}).
- **Few-shot:** K = 1, 5, 10 labelled images per class, drawn only from the training folds;
  10 independent draws per K, reported as mean ± sd. The table shows the median draw.
- **Evaluation protocol:** zero-shot methods involve no training, so they are scored on every
  image. Probes are scored **out-of-fold** with 5-fold `StratifiedGroupKFold` by patient: every
  image is predicted by a model that never saw that patient. All methods are therefore compared
  on the same 2,469 images, and all 20 oral-cancer images contribute to cancer recall (a single
  15% test split contained only three, which made cancer recall jump between 0/33/67/100%).
- **Metrics:** balanced accuracy, macro-F1, per-class recall, confusion matrices and macro
  one-vs-rest AUROC. 95% intervals come from a **patient-level** bootstrap ({n_boot} resamples of whole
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
{chr(10).join(_classification_rows(results, zero_shot + probes))}

![Balanced accuracy comparison](../figures/balanced_accuracy_comparison.png)

Findings:

1. **BiomedCLIP is clearly better than CLIP zero-shot.** CLIP zero-shot balanced accuracy is
   {min(clip_zs_range):.3f}–{max(clip_zs_range):.3f}, around chance (0.250). BiomedCLIP reaches
   {min(results[n]['balanced_accuracy'] for n in present if n.startswith('biomedclip')):.3f}–{max(results[n]['balanced_accuracy'] for n in present if n.startswith('biomedclip')):.3f}.
   Biomedical pretraining matters for this domain.
2. **Prompt wording changes behaviour more than accuracy.** Prompt strategies move predictions
   between classes. For example, CLIP with descriptive prompts labels {results['clip_descriptive_ensemble']['per_class']['Healthy']['recall']:.0%}
   of Healthy images correctly but almost nothing else. For BiomedCLIP, the three strategies'
   confidence intervals overlap, so no strategy is clearly best. Clinically descriptive and
   LLM-drafted prompts did not reliably beat plain class names.
3. **Zero-shot is not good enough to annotate four classes unattended.** The best zero-shot model
   is roughly level with a 1-shot BiomedCLIP probe ({bm1.get('few_shot_repeats', {}).get('balanced_accuracy', {}).get('mean', float('nan')):.3f}
   mean over draws) and well below the 10-shot ({bm10.get('few_shot_repeats', {}).get('balanced_accuracy', {}).get('mean', float('nan')):.3f})
   and full ({bm_probe['balanced_accuracy']:.3f}) probes. Zero-shot is worth about one labelled
   image per class. *Variation from normal* is the lowest-recall class for the full and 5/10-shot
   probes; it is visually close to Healthy.
4. **Label-free prior correction did not help** (change in balanced accuracy:
   {min(calib_delta):+.3f} to {max(calib_delta):+.3f}). It spreads predictions across classes, but
   the bias it removes is partly correct given the 87% Healthy prevalence, and it weakens the
   confidence signal for error ranking. This is reported as a negative result; full numbers are in
   `outputs/reports/results_summary.md`.

### Triage: are the scores useful for ordering expert review?

| Experiment | Error AUROC | Errors in first 10% | Suspicious AUROC | OPMD+cancer in first 20% | Cancer in first 20% |
|---|---:|---:|---:|---:|---:|
{chr(10).join(_triage_rows(results, zero_shot + [f'{m}_linear_probe' for m in MODELS] + [f'{m}_linear_probe_10shot' for m in MODELS]))}

![Suspicion review curves](../figures/suspicion_review_curves.png)

![Error review curves](../figures/error_review_curves.png)

Findings:

1. **Suspicion ranking is the most useful zero-shot output.** With {best_sus}, reviewing the 20%
   of images with the highest OPMD + cancer score finds {_pct(sus['suspicious']['recall_at_budget']['20pct'])}
   of all OPMD/cancer images (random order: 20%) and {_pct(sus['oral_cancer']['recall_at_budget']['20pct'])}
   of oral cancers. This is close to the 10-shot BiomedCLIP probe
   ({_pct(sus_at('biomedclip_linear_probe_10shot'))}) without any labels. For annotation, this means
   experts can label the high-risk minority classes first.
2. **Confidence is a weak error detector for zero-shot models.** Error-detection AUROC is
   {min(zs_err):.2f}–{max(zs_err):.2f} for zero-shot, against {min(probe_err):.2f}–{max(probe_err):.2f}
   for the supervised probes. Below 0.5 (CLIP with class names), a model is *most*
   confident when it is wrong, so “review the least-confident first” must be validated before use.
3. **A bad prompt can invert triage.** {worst_sus} has a suspicious-class AUROC of
   {results[worst_sus]['suspicion']['suspicious']['auroc']:.3f}, worse than random. It would push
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
python scripts\\generate_final_report.py
python scripts\\generate_presentation.py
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
"""


def format_table(rows: list[list[str]]) -> str:
    headers = [
        "| Experiment | Accuracy | Balanced accuracy | Macro-F1 | Cancer recall | Non-Cancer recall |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    return "\n".join(headers + ["| " + " | ".join(row) + " |" for row in rows])


def main() -> None:
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    if "clip_linear_probe" in results and len(
        results["clip_linear_probe"].get("per_class", {})
    ) == 4:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(generate_smart_om_report(results), encoding="utf-8")
        print(OUTPUT)
        return
    experiment_names = [
        "clip_class_names",
        "clip_descriptive_ensemble",
        "clip_llm_reviewed",
        "biomedclip_class_names",
        "biomedclip_descriptive_ensemble",
        "biomedclip_llm_reviewed",
        "clip_linear_probe",
        "clip_linear_probe_1shot",
        "clip_linear_probe_5shot",
        "clip_linear_probe_10shot",
    ]
    rows = []
    for name in experiment_names:
        metrics = results.get(name)
        if not metrics or "accuracy" not in metrics:
            continue
        per_class = metrics.get("per_class", {})
        rows.append([
            name.replace("_", " ").title(),
            f"{metrics['accuracy']:.3f}",
            f"{metrics['balanced_accuracy']:.3f}",
            f"{metrics['macro_f1']:.3f}",
            f"{per_class.get('Cancer', {}).get('recall', float('nan')):.3f}",
            f"{per_class.get('Non-Cancer', {}).get('recall', float('nan')):.3f}",
        ])

    top_zero_shot = max(
        (
            (name, value)
            for name, value in results.items()
            if name in {
                "clip_class_names",
                "clip_descriptive_ensemble",
                "clip_llm_reviewed",
                "biomedclip_class_names",
                "biomedclip_descriptive_ensemble",
                "biomedclip_llm_reviewed",
            }
        ),
        key=lambda item: item[1]["balanced_accuracy"],
    )
    bootstrap = results.get("clip_linear_probe", {}).get("bootstrap", {}).get(
        "balanced_accuracy", {}
    )
    triage_lines = []
    for name, value in results.items():
        if name.endswith("_triage"):
            triage_lines.append(
                f"| {name.removesuffix('_triage').replace('_', ' ').title()} "
                f"| {value.get('wrong_count', 0)} "
                f"| {value.get('wrong_review_recall_at_10pct', 0):.1%} |"
            )

    content = f"""# OralTriage-VLM — final project report

## Project title

**Project C: Zero-Shot Learning — Zero-Shot Triage of Oral Cavity Photographs Using
Vision-Language Models and Clinically Informed Text Prompts**

## Abstract

At the start of an annotation project, expert labels may be unavailable. This project tests
whether pretrained vision-language models can provide useful initial rankings for oral
photographs without task-specific training. CLIP and BiomedCLIP were compared using class-name,
descriptive-ensemble, and LLM-drafted prompts. A frozen-CLIP linear probe and 1-, 5-, and
10-example-per-class probes were evaluated on the same held-out split. Balanced accuracy,
per-class recall, confusion matrices, bootstrap intervals, and confidence-based error ranking
were recorded. The available archive contains binary Cancer/Non-Cancer labels, not the intended
four-class SMART-OM schema. The results are therefore a binary proof-of-concept and do not
establish four-class or clinical diagnostic performance.

## 1. Research question and objectives

**Primary question:** How useful are CLIP-family vision-language models for zero-shot ranking
of oral cavity photographs for expert review?

Objectives:

1. Compare CLIP and BiomedCLIP using three prompt strategies.
2. Measure overall and class-balanced performance, per-class recall, and error patterns.
3. Test whether similarity-based ranking concentrates incorrect predictions near the top.
4. Compare zero-shot results with frozen-CLIP supervised and few-shot linear probes.
5. Provide an auditable, reproducible pipeline and a research-facing Streamlit dashboard.

## 2. Dataset and label scope

The locally available Bangladesh Multi-Institution archive contains **800 images** organized
into **Cancer (330)** and **Non-Cancer (470)** folders across four institutions. No patient
identifiers were found in the archive. The experiment uses a stratified image-level split:

| Partition | Images |
|---|---:|
| Train | 560 |
| Validation | 120 |
| Test | 120 |

The held-out test set contains 50 Cancer and 70 Non-Cancer images. The split seed is 42.
Because patient IDs were unavailable, this is **not a patient-level split**; duplicate or
related images across partitions cannot be ruled out. Institutions were not held out, so
cross-institution generalization was not tested.

The source labels are retained as binary. **Non-Cancer is not equivalent to Healthy, normal
variation, or OPMD.** SMART-OM and the Sri Lankan dataset were not available in the local
workspace for this run. Zenodo record 10664056 is restricted access (CC BY-NC-ND 4.0); the
record requires an affiliated access request and disallows modifications, derivatives, and
adaptations. Do not download or use it without approval and clarification from its owners.
SMART-OM access must be arranged through the course collaborators. Do not combine source labels
without a written mapping table.

## 3. Methods

### 3.1 Zero-shot models

- **CLIP:** general-purpose pretrained image-text model.
- **BiomedCLIP:** biomedical-domain pretrained image-text model.

For each image and candidate class, image and text embeddings are compared using normalized
similarity scores. The highest-scoring class is returned as the prediction. Softmax similarity
scores are relative to the candidate classes and are **not calibrated probabilities**.

### 3.2 Prompt strategies

- **Class names:** short labels / category phrases.
- **Descriptive ensemble:** several visual descriptions are embedded per class and aggregated.
- **LLM-drafted prompts:** candidate prompts drafted with language-model assistance. The local
  prompt list is exploratory; it has not received independent clinical validation. The internal
  strategy key `llm_reviewed` should not be taken as evidence of clinical approval.

Prompt choice can change results substantially; prompt performance should be interpreted as an
ablation, not a clinically validated prompt-selection procedure.

### 3.3 Supervised baselines

A logistic-regression linear probe is trained on frozen CLIP image embeddings with balanced
class weights. Few-shot variants sample up to 1, 5, or 10 training examples per class from the
training partition only. The validation partition is reserved for configuration; all reported
metrics use the held-out test partition.

### 3.4 Metrics and uncertainty

Reported metrics include accuracy, balanced accuracy, per-class precision / recall / F1,
macro-F1, weighted-F1, confusion matrices, and percentile bootstrap intervals for accuracy,
balanced accuracy, and macro-F1. The bootstrap resamples image-level test predictions; it does
not account for patient clustering and may understate uncertainty when images are correlated.

Predictive entropy and top-two score margin are descriptive uncertainty indicators, not
calibrated clinical risk. Error recall in the top 10% measures the fraction of all wrong
predictions found among the highest-confidence tenth of cases.

## 4. Results

{format_table(rows)}

The strongest zero-shot balanced accuracy was **{top_zero_shot[1]['balanced_accuracy']:.3f}**
for **{top_zero_shot[0].replace('_', ' ')}**. The full frozen-CLIP linear probe achieved
**{results['clip_linear_probe']['accuracy']:.3f} accuracy**, **{results['clip_linear_probe']['balanced_accuracy']:.3f}
balanced accuracy**, and **{results['clip_linear_probe']['macro_f1']:.3f} macro-F1**. Its
bootstrap 95% percentile interval for balanced accuracy was
**[{bootstrap.get('lower', float('nan')):.3f}, {bootstrap.get('upper', float('nan')):.3f}]**.

The full probe's per-class recall was **{results['clip_linear_probe']['per_class']['Cancer']['recall']:.1%}
for Cancer** and **{results['clip_linear_probe']['per_class']['Non-Cancer']['recall']:.1%}
for Non-Cancer**. See the saved confusion-matrix PNGs for counts.

### Error-ranking analysis

| Experiment | Incorrect predictions | Error recall in top 10% |
|---|---:|---:|
{chr(10).join(triage_lines)}

The zero-shot error-ranking results do not consistently show errors concentrated at the top
of the score ranking. The scores should therefore not be treated as a dependable review-priority
mechanism without further validation.

### Few-shot trend

Performance increases from 1 to 5 to 10 examples per class in balanced accuracy, but these
few-shot results are still from the same binary image-level split. They do not prove that the
model generalizes to unseen patients, institutions, or the target four-class task.

## 5. Interpretation

The experiments demonstrate that zero-shot classification is highly prompt-sensitive and that
the supervised linear probe performs better on this binary test partition. The observed 10-shot
results provide an initial estimate of how limited labels affect the baseline. This is useful
as an annotation-bootstrap experiment, but it does not demonstrate screening or diagnostic
readiness. Patient-level leakage, institution overlap, dataset shift, and small test size limit
generalization claims.

## 6. Localization stretch goal

An optional Grounding DINO-to-SAM inference module and mask IoU / Dice metrics are implemented.
Quantitative localization was **not run** because the available Bangladesh archive has no lesion
masks, and no authorized Sri Lankan polygon/mask files were present locally. SAM inference
requires the Segment Anything package and an explicit checkpoint. Any localization score must
be computed only against expert ground-truth annotations; generated masks alone are not evidence
of localization accuracy.

## 7. Team responsibilities

- **Student 1 — clinical prompts and label mapping:** define class descriptions, draft prompts,
  obtain independent clinical review, document ambiguity, and verify dataset mappings.
- **Student 2 — models and evaluation:** run CLIP / BiomedCLIP, control splits and seeds, report
  balanced metrics, recall, confusion matrices, bootstrap intervals, and prompt comparisons.
- **Student 3 — baseline, triage, localization:** run linear and few-shot probes, analyze error
  ranking and uncertainty, and lead mask-based localization when annotations are available.

## 8. Reproducibility and artifacts

Run the combined benchmark:

```powershell
python main.py --dataset-format bangladesh --dataset-archive "C:\\Aryan\\masters\\Dataset 1.zip" --mode all --few-shot 1 5 10 --bootstrap-samples 1000
```

Artifacts:

- Metrics: `outputs/metrics/experiment_results.json`
- Per-image predictions: `outputs/predictions/`
- Confusion matrices: `outputs/figures/`
- Split summary: `outputs/reports/split_report.json`
- Streamlit dashboard: `streamlit run app/streamlit_app.py`

The supplied Bangladesh archive did not include its original publication citation or terms.
Verify the original source and permitted use with the course team before external sharing or
publication. The Sri Lankan record's original publication is: N.S. Piyarathne et al.,
"A comprehensive dataset of annotated oral cavity images for diagnosis of oral cancer and oral
potentially malignant disorders," *Oral Oncology*, 156, 106946 (2024),
doi: [10.1016/j.oraloncology.2024.106946](https://doi.org/10.1016/j.oraloncology.2024.106946).

## 9. Limitations and ethics

- The available data are binary, not the required four-class dataset.
- Patient IDs were absent; image-level splitting can leak patient-specific information.
- No institution-held-out validation was run.
- The LLM-drafted prompts are not independently clinically validated.
- Bootstrap resampling is image-level and does not model clustered patient data.
- No formal localization results or mask evaluation are available.
- The source citation, consent, and license must be confirmed.
- Similarity and uncertainty values are not diagnosis probabilities.
- This is a research prototype, not a screening or diagnostic system. Expert assessment must
  not be replaced or delayed based on its output.

## 10. Conclusion

The local dataset supports a reproducible binary benchmark comparing zero-shot CLIP,
BiomedCLIP, prompt strategies, and supervised / few-shot CLIP probes. It does **not** satisfy
the four-class Project C dataset requirement. The results support discussion of prompt
sensitivity and the effect of small labelled sets, while patient-level and external validation
remain necessary before making generalization claims.
"""
    OUTPUT.write_text(content, encoding="utf-8")
    print(OUTPUT)


if __name__ == "__main__":
    main()
