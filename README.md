# OralTriage-VLM

This project implements **Project C: Zero-Shot Learning — Zero-Shot Triage of Oral Cavity
Photographs Using Vision-Language Models and Clinically Informed Text Prompts**. It compares
pretrained CLIP and BiomedCLIP, prompt strategies, a frozen-CLIP linear probe, confidence-based
review ranking, few-shot variants, and optional text-grounded localization.

The app and experiments are research prototypes. Similarity and uncertainty scores are not
calibrated clinical probabilities or diagnoses.

## Project structure

```text
OralTriage-VLM/
├── app/
├── configs/
├── data/
├── notebooks/
├── outputs/
├── src/
├── tests/
├── .gitignore
├── main.py
├── README.md
├── requirements.txt
└── ...
```

## Setup (Windows + VS Code)

```powershell
cd C:\Aryan\masters\OralTriage-VLM
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Dataset setup

Place the dataset under `data/raw` using the structure described in `data/README.md`.

If the dataset is missing, the project raises clear errors instead of silently proceeding.

## Run tests

```powershell
pytest -q
```

## Run the app

```powershell
streamlit run app/streamlit_app.py
```

## Main entry point

```powershell
python main.py
```

## Complete reproducible workflow

```powershell
python main.py --mode all          # auto-detects data/raw/SMART-OM.zip
python scripts\generate_final_report.py
python scripts\generate_presentation.py
```

Useful flags: `--few-shot 1 5 10` (default), `--few-shot-repeats 10`, `--cv-folds 5`,
`--bootstrap-samples 1000`, `--mode clip|biomedclip|baseline|dataset`.

The pipeline:

1. discovers valid images in the four classes and assigns each to its patient group;
2. encodes every image **once per model** (CLIP, BiomedCLIP) and caches the embeddings in
   `outputs/cache/`, so every experiment reuses identical features and reruns take seconds;
3. **zero-shot** (CLIP and BiomedCLIP × class-name / descriptive-ensemble / LLM-drafted prompts)
   is scored on **all** labelled images, since no training is involved. Each strategy also has a
   `_calibrated` variant with a **label-free prior correction**: each class's mean logit over the
   unlabelled pool is subtracted, which removes the bias towards a single class without any labels;
4. **supervised linear probes** (CLIP and BiomedCLIP features) are scored **out-of-fold** with
   5-fold patient-grouped cross-validation. C is tuned by inner patient-grouped CV on the
   training folds only. Zero-shot and supervised methods are therefore compared on the same
   images, and all 20 oral-cancer images count (a single 15% test split held only three);
5. **few-shot probes** (1/5/10 images per class) are repeated over 10 random draws and
   report mean ± sd;
6. **triage analysis**: the review queue is ordered *least confident first*. It reports
   error-detection AUROC (confidence, margin, entropy), the share of errors found at a 5/10/20/30%
   review budget against a random queue, and accuracy if the reviewed images were corrected;
7. **suspicion ranking**: images ranked by P(OPMD)+P(cancer) — do OPMD/cancer images reach the
   expert first, even when the 4-way argmax is wrong?
8. bootstrap 95% intervals resample **whole patients**.

Outputs: `outputs/reports/results_summary.md` (one table with every experiment),
`outputs/metrics/summary.csv`, `outputs/metrics/experiment_results.json`,
`outputs/predictions/*.csv` (per-image scores for every class),
`outputs/figures/balanced_accuracy_comparison.png`, `error_review_curves.png`,
`suspicion_review_curves.png`, per-experiment confusion matrices, and
`outputs/reports/cv_report.json` (fold sizes, class counts, patient-overlap audit).

### Project C research design

The intended primary label set is Healthy, Variations from Normal, Oral Potentially Malignant
Disorders (OPMD), and Oral Cancer. The project compares:

1. CLIP and BiomedCLIP with class-name, descriptive-ensemble, and LLM-drafted prompts.
2. Balanced accuracy, per-class recall, macro-F1, confusion matrices, and bootstrap intervals.
3. A supervised logistic-regression linear probe over frozen CLIP image features.
4. Whether similarity-based ranking surfaces incorrect predictions for earlier expert review.
5. Optional 1-, 5-, and 10-shot linear probes and Grounding DINO + SAM localization.

The LLM-drafted prompt set is exploratory and must receive independent clinical review before
being described as clinically validated.

### Advanced evaluation

The pipeline also reports bootstrap 95% intervals for balanced accuracy and macro F1,
predictive entropy and top-two margins for individual scores, and optional few-shot
CLIP linear-probe experiments:

```powershell
python main.py --dataset-root data/raw --mode baseline --few-shot 1 5 10 --bootstrap-samples 1000
```

Few-shot examples are drawn only from each cross-validation training fold (never from the
evaluated patients), K per class, and repeated over independent draws. Entropy and margin values describe model uncertainty; they
are not calibrated clinical probabilities and must not be presented as diagnosis certainty.

### Bangladesh binary dataset

The supplied Bangladesh Multi-Institution archive contains `Cancer` and `Non_Cancer` folders
from four institutions. This is a separate **binary** experiment; Non-Cancer must not be interpreted
as Healthy or as a specific OPMD class. Run it with:

```powershell
python main.py --dataset-format bangladesh --dataset-archive "C:\Aryan\masters\Dataset 1.zip" --mode all
```

The archive is extracted under `data/processed/bangladesh`. Patient identifiers are not present in
the archive, so this run uses a stratified image-level split, not a patient-level split. Results
should be interpreted with this limitation and the dataset's source/usage terms in mind.

### Bangladesh binary comparison

```powershell
python main.py --dataset-format bangladesh --dataset-archive "C:\Aryan\masters\Dataset 1.zip" --mode all --few-shot 1 5 10 --bootstrap-samples 1000
python scripts\generate_final_report.py
python scripts\generate_presentation.py
```

Outputs include metrics JSON, per-image predictions, confusion-matrix figures, split metadata,
the final report, and a PowerPoint presentation under `outputs/`.

The Bangladesh data are **binary Cancer/Non-Cancer** and do not satisfy the intended four-class
SMART-OM evaluation. Non-Cancer is not interchangeable with Healthy, normal variation, or OPMD.
No patient-level or institution-held-out validation can be claimed for this archive.

### SMART-OM four-class benchmark

The official [SMART-OM Figshare record](https://doi.org/10.6084/m9.figshare.31341790.v1)
contains a 1 GB archive of 2,469 images from 331 subjects, with four intended classes and
VGG Image Annotator polygon data. Download the archive from Figshare, then run:

```powershell
python main.py --dataset-format smart-om --dataset-archive "C:\path\to\SMART-OM.zip" --mode all --few-shot 1 5 10 --bootstrap-samples 1000
```

The loader uses the original `Unannotated` photographs for classification and parses the
anonymized subject ID from the source filename to keep subjects together in the split. It does
not mix annotated variants of the same photograph into the classification set. Inspect class
counts and split metadata before reporting results. The Figshare record does not specify a
dataset license in its API metadata; verify conditions with the authors before sharing the
archive, derived annotations, or results outside the course.

Generate the current four-class report and presentation after the SMART-OM run:

```powershell
python scripts\generate_final_report.py
python scripts\generate_presentation.py
```

The dataset publication is: P. D. Madan Kumar et al., “A Smartphone-based Comprehensive Dataset
of Annotated Oral Cavity Images for Enhanced Oral Disease Diagnosis,” *Scientific Data* 13 (2026),
doi: [10.1038/s41597-026-06954-5](https://doi.org/10.1038/s41597-026-06954-5). The associated
SMART-OM dataset record is [10.6084/m9.figshare.31341790.v1](https://doi.org/10.6084/m9.figshare.31341790.v1).

The Sri Lankan Zenodo record `10664056` is restricted access (CC BY-NC-ND 4.0). Access requires
an affiliation email and a request; the record terms prohibit modifications, derivatives, and
adaptations. Do not download or use it unless access is approved and the permitted research
activity is confirmed with the dataset owners. SMART-OM access must likewise be arranged through
the course collaborators when required by the course or research team.

## Notes

- The project is designed for Windows and GPU/CPU fallback.
- Zero-shot model execution requires `torch`, `transformers`, and optional `open-clip` dependencies.
- Clinical output is experimental and for research use only.
