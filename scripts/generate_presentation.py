from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import ChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / "outputs" / "metrics" / "experiment_results.json"
OUT = ROOT / "outputs" / "reports" / "OralTriage-VLM_Final_Presentation.pptx"


def add_title(slide, title: str, subtitle: str | None = None) -> None:
    slide.shapes.title.text = title
    if subtitle:
        body = slide.placeholders[1]
        body.text = subtitle


def add_bullets(slide, bullets: list[str]) -> None:
    box = slide.placeholders[1].text_frame
    box.text = ""
    for index, bullet in enumerate(bullets):
        paragraph = box.paragraphs[0] if index == 0 else box.add_paragraph()
        paragraph.text = bullet
        paragraph.level = 0
        paragraph.font.size = Pt(22)


def _picture_slide(prs, title: str, image: Path, note: str | None = None) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = title
    if image.exists():
        slide.shapes.add_picture(str(image), Inches(0.6), Inches(1.3), height=Inches(5.6))
    if note:
        box = slide.shapes.add_textbox(Inches(8.4), Inches(1.6), Inches(4.6), Inches(5)).text_frame
        box.word_wrap = True
        for index, line in enumerate(note.split("\n")):
            paragraph = box.paragraphs[0] if index == 0 else box.add_paragraph()
            paragraph.text = line
            paragraph.font.size = Pt(16)


def _table_slide(prs, title: str, headers: list[str], rows: list[list[str]]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = title
    table = slide.shapes.add_table(
        len(rows) + 1, len(headers), Inches(0.35), Inches(1.25), Inches(12.65), Inches(0.4 * (len(rows) + 1))
    ).table
    for column, header in enumerate(headers):
        table.cell(0, column).text = header
    for row_index, row in enumerate(rows, start=1):
        for column, value in enumerate(row):
            table.cell(row_index, column).text = value
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.size = Pt(13)


def _fit_layout(prs) -> None:
    """Default templates are 4:3; stretch titles/bodies to the 16:9 slide so text does not collide."""
    for slide in prs.slides:
        for shape in slide.placeholders:
            kind = shape.placeholder_format.type
            if slide.slide_layout == prs.slide_layouts[0]:
                continue
            if shape == slide.shapes.title:
                shape.left, shape.top, shape.width, shape.height = Inches(0.5), Inches(0.25), Inches(12.3), Inches(0.9)
                for paragraph in shape.text_frame.paragraphs:
                    paragraph.font.size = Pt(30)
            elif kind is not None and shape.placeholder_format.idx == 1:
                shape.left, shape.top, shape.width, shape.height = Inches(0.7), Inches(1.4), Inches(12.0), Inches(5.6)


def generate_smart_om_presentation(data: dict) -> None:
    labels = [
        "Healthy",
        "Variations from Normal",
        "Oral Potentially Malignant Disorders",
        "Oral Cancer",
    ]
    models = ("clip", "biomedclip")
    zero_shot_names = [f"{m}_{s}" for m in models for s in ("class_names", "descriptive_ensemble", "llm_reviewed")]
    figures = ROOT / "outputs" / "figures"

    def ci(name):
        metrics = data[name]
        boot = metrics.get("bootstrap", {}).get("balanced_accuracy", {})
        return f"{metrics['balanced_accuracy']:.3f} [{boot.get('lower', 0):.2f}–{boot.get('upper', 0):.2f}]"

    def sus(name, key="suspicious"):
        return data[name].get("suspicion", {}).get(key, {})

    best_zs = max(zero_shot_names, key=lambda n: data[n]["balanced_accuracy"])
    best_sus = max(zero_shot_names, key=lambda n: sus(n).get("auroc") or 0)
    bs, bc = sus(best_sus), sus(best_sus, "oral_cancer")
    probe = data["biomedclip_linear_probe"]

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "OralTriage-VLM"
    slide.placeholders[1].text = (
        "Zero-shot triage of oral cavity photographs\n"
        "How far does zero-shot get, and are its scores useful for triage?"
    )

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Research question")
    add_bullets(slide, [
        "Annotation projects start with no labels: can vision-language models help from day one?",
        "CLIP vs BiomedCLIP × class-name, descriptive-ensemble and LLM-drafted prompts.",
        "Compared with supervised and 1/5/10-shot linear probes on the same frozen features.",
        "Triage: do low-confidence images contain the errors? Do OPMD/cancer images reach the expert first?",
        "Research benchmark only: scores are not diagnoses or calibrated probabilities.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Data and evaluation design")
    add_bullets(slide, [
        "SMART-OM: 2,469 images; Healthy 2,145 · Variation 179 · OPMD 125 · Cancer 20 (10 patients).",
        "Zero-shot needs no training, so it is scored on all images.",
        "Probes: out-of-fold, 5-fold cross-validation grouped by patient; C tuned on training folds only.",
        "All 20 cancers count (a single 15% test split held only 3).",
        "Few-shot: 10 random draws per K, reported as mean ± sd.",
        "95% CIs from a patient-level bootstrap; embeddings cached, so results are fully reproducible.",
    ])

    rows = []
    for name in zero_shot_names + [f"{m}_linear_probe{x}" for m in models for x in ("_1shot", "_10shot", "")]:
        if name not in data:
            continue
        metrics = data[name]
        rep = metrics.get("few_shot_repeats", {}).get("balanced_accuracy")
        rows.append([
            name,
            ci(name) + (f"  (±{rep['std']:.3f})" if rep else ""),
            f"{metrics['macro_f1']:.3f}",
            " / ".join(f"{metrics['per_class'][label]['recall']:.0%}" for label in labels),
        ])
    _table_slide(prs, "Classification results (balanced accuracy, 95% CI)",
                 ["Experiment", "Balanced acc. [95% CI]", "Macro-F1", "Recall H / V / OPMD / Ca"], rows)

    _picture_slide(
        prs, "Zero-shot vs trained probes", figures / "balanced_accuracy_comparison.png",
        f"Best zero-shot: {best_zs}\nbalanced acc. {data[best_zs]['balanced_accuracy']:.3f} (chance 0.25)\n\n"
        "CLIP zero-shot ≈ chance; BiomedCLIP clearly above.\n\n"
        f"Zero-shot ≈ 1-shot probe ({data['biomedclip_linear_probe_1shot']['few_shot_repeats']['balanced_accuracy']['mean']:.3f}).\n"
        f"Full BiomedCLIP probe: {probe['balanced_accuracy']:.3f}.\n\n"
        "Label-free prior correction did not help (negative result).",
    )

    _picture_slide(
        prs, "Triage: do OPMD / cancer images reach the expert first?", figures / "suspicion_review_curves.png",
        f"Rank by P(OPMD) + P(cancer)\n\n{best_sus}, no labels:\n"
        f"• first 20% of queue holds {bs['recall_at_budget']['20pct']:.0%} of OPMD+cancer\n"
        f"• and {bc['recall_at_budget']['20pct'] * bc['positives']:.0f}/{bc['positives']} cancers\n"
        f"• AUROC {bs['auroc']:.3f}\n\n"
        f"≈ 10-shot probe ({sus('biomedclip_linear_probe_10shot')['recall_at_budget']['20pct']:.0%}).\n\n"
        f"Caution: {min(zero_shot_names, key=lambda n: sus(n).get('auroc') or 1)} is worse than random.",
    )

    zs_err = [data[f"{n}_triage"]["signals"]["low_confidence"]["error_detection_auroc"] for n in zero_shot_names]
    pr_err = [data[f"{m}_linear_probe_triage"]["signals"]["low_confidence"]["error_detection_auroc"] for m in models]
    _picture_slide(
        prs, "Triage: do low-confidence images contain the errors?", figures / "error_review_curves.png",
        "Queue: least confident first.\n\n"
        f"Error-detection AUROC\n• zero-shot: {min(zs_err):.2f}–{max(zs_err):.2f}\n• supervised probes: {min(pr_err):.2f}–{max(pr_err):.2f}\n\n"
        "Zero-shot confidence is a weak error signal; ranking by suspicion is more useful.\n\n"
        "(An earlier version ranked most-confident first; corrected and unit-tested.)",
    )

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "What this means for an expert-in-the-loop tool")
    add_bullets(slide, [
        "Day 0: BiomedCLIP + descriptive prompts to ORDER the queue by suspicion, not to pre-fill labels.",
        "After ~10 labels per class: switch to a few-shot probe (trains in seconds, better labels and ranking).",
        "Check every prompt set on a small labelled sample: one inverted the ranking.",
        "Variation from normal vs Healthy remains the hardest distinction.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Limitations")
    add_bullets(slide, [
        "20 cancer images from 10 patients: cancer figures rest on very few patients.",
        "Patient IDs inferred from filenames (321 vs 331 reported); no institution-held-out test.",
        "Prompts not independently clinician-reviewed; best configuration picked on the same data.",
        "No quantitative Grounding DINO + SAM localisation.",
        "Confirm dataset terms before redistribution. Never use outputs to diagnose.",
    ])

    _fit_layout(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(OUT)


def main() -> None:
    data = json.loads(METRICS.read_text(encoding="utf-8"))
    if "clip_linear_probe" in data and len(
        data["clip_linear_probe"].get("per_class", {})
    ) == 4:
        generate_smart_om_presentation(data)
        return
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "OralTriage-VLM"
    slide.placeholders[1].text = (
        "Zero-shot triage of oral cavity photographs\n"
        "CLIP, BiomedCLIP and supervised few-shot comparison"
    )

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Project objective")
    add_bullets(slide, [
        "Compare pretrained vision-language models without task-specific classification training.",
        "Evaluate three clinically informed prompt strategies.",
        "Assess balanced accuracy, per-class recall and confusion matrices.",
        "Compare zero-shot results with frozen-CLIP linear-probe baselines.",
        "Use model ranking to estimate which uncertain cases should receive expert review.",
        "Do not describe outputs as clinical diagnosis or calibrated probability.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Models and prompt strategies")
    add_bullets(slide, [
        "CLIP: general-purpose vision-language contrastive model.",
        "BiomedCLIP: biomedical-domain vision-language model.",
        "Prompt A: class names.",
        "Prompt B: descriptive clinical prompt ensembles.",
        "Prompt C: exploratory LLM-drafted prompts; independent clinical validation is pending.",
        "Baseline: logistic regression on frozen CLIP image features.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Dataset used")
    add_bullets(slide, [
        "Bangladesh Multi-Institution Oral Cancer Dataset.",
        "800 images: 330 Cancer and 470 Non-Cancer.",
        "Four source institutions.",
        "No patient identifiers were supplied.",
        "Stratified image-level split: 560 train, 120 validation, 120 test.",
        "Cancer / Non-Cancer is not the four-class SMART-OM schema.",
        "Non-Cancer cannot be interpreted as healthy or OPMD.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Few-shot and supervised comparison"
    chart_data = ChartData()
    chart_data.categories = ["1-shot", "5-shot", "10-shot", "Full probe"]
    chart_data.add_series(
        "Balanced accuracy",
        [
            data["clip_linear_probe_1shot"]["balanced_accuracy"],
            data["clip_linear_probe_5shot"]["balanced_accuracy"],
            data["clip_linear_probe_10shot"]["balanced_accuracy"],
            data["clip_linear_probe"]["balanced_accuracy"],
        ],
    )
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(1),
        Inches(1.5),
        Inches(11.3),
        Inches(5),
        chart_data,
    ).chart
    chart.has_legend = True
    chart.has_title = False
    chart.value_axis.minimum_scale = 0
    chart.value_axis.maximum_scale = 1

    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Zero-shot prompt comparison"
    zero_shot_names = [
        "clip_class_names",
        "clip_descriptive_ensemble",
        "clip_llm_reviewed",
        "biomedclip_class_names",
        "biomedclip_descriptive_ensemble",
        "biomedclip_llm_reviewed",
    ]
    table = slide.shapes.add_table(
        len(zero_shot_names) + 1,
        5,
        Inches(0.5),
        Inches(1.45),
        Inches(12.3),
        Inches(4.8),
    ).table
    headers = ["Model / prompt", "Accuracy", "Balanced acc.", "Macro-F1", "Cancer recall"]
    for column, header in enumerate(headers):
        table.cell(0, column).text = header
    for row_index, name in enumerate(zero_shot_names, start=1):
        metrics = data[name]
        table.cell(row_index, 0).text = name.replace("_", " ").title()
        table.cell(row_index, 1).text = f"{metrics['accuracy']:.3f}"
        table.cell(row_index, 2).text = f"{metrics['balanced_accuracy']:.3f}"
        table.cell(row_index, 3).text = f"{metrics['macro_f1']:.3f}"
        table.cell(row_index, 4).text = f"{metrics['per_class']['Cancer']['recall']:.3f}"

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Key binary benchmark result")
    add_bullets(slide, [
        "Full frozen-CLIP linear probe: 95.83% accuracy.",
        "Balanced accuracy: 95.29%.",
        "Macro-F1: 95.67%.",
        "Cancer recall: 92.00%.",
        "Non-Cancer recall: 98.57%.",
        "1-shot: 61.00% balanced accuracy.",
        "5-shot: 78.14% balanced accuracy.",
        "10-shot: 79.29% balanced accuracy.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Error and triage interpretation")
    add_bullets(slide, [
        "Similarity scores rank cases but are not calibrated probabilities.",
        "Entropy and top-two margin expose ambiguous predictions.",
        "Wrong-prediction ranking measures whether likely errors receive review priority.",
        "Top-10% error recall varies from 0.0% to 12.0% across zero-shot experiments.",
        "Bootstrap intervals describe held-out sampling uncertainty.",
        "No patient IDs means patient or duplicate-image leakage cannot be ruled out.",
        "Cross-institution generalization was not independently tested.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Limitations")
    add_bullets(slide, [
        "The completed benchmark is binary, not the full four-class Project C task.",
        "SMART-OM and the Sri Lankan localization set were not locally available.",
        "Zenodo 10664056 is restricted; its terms require an approved request and prohibit derivative adaptations.",
        "No formal Grounding DINO + SAM mask evaluation was possible without masks.",
        "LLM prompt wording remains a reviewed prompt draft, not an independent clinical validation.",
        "Dataset terms and original citation require final verification before publication.",
        "The system is research-only and must not diagnose or replace clinical assessment.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Future and release plan")
    add_bullets(slide, [
        "Add the authorized SMART-OM four-class dataset.",
        "Repeat patient-level and institution-held-out splits.",
        "Map labels explicitly and audit every cross-dataset transformation.",
        "Conduct independent clinical prompt review.",
        "Run localization when masks and licences are available.",
        "Add calibration plots, AUROC and external-cohort validation.",
        "Publish only after consent, licence and attribution review.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Conclusion")
    add_bullets(slide, [
        "A complete reproducible pipeline was implemented.",
        "CLIP, BiomedCLIP, zero-shot prompts and supervised baselines are available.",
        "Few-shot learning improves rapidly between 1 and 10 examples per class.",
        "The full linear probe is the strongest completed binary benchmark.",
        "These results are useful for research and expert-review workflow design.",
        "They do not establish clinical diagnostic performance.",
    ])

    slide = prs.slides.add_slide(prs.slide_layouts[1])
    add_title(slide, "Three-student work split")
    add_bullets(slide, [
        "Student 1: clinical prompt design, source-label mapping and independent review.",
        "Student 2: CLIP / BiomedCLIP experiments, split control and evaluation.",
        "Student 3: linear and few-shot baselines, triage analysis and localization.",
        "All students: verify dataset licence, consent, attribution and ethical restrictions.",
    ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
