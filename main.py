"""OralTriage-VLM experiment pipeline.

Evaluation design
-----------------
* Zero-shot methods need no training, so they are scored on **every** labelled image.
* Supervised and few-shot probes are scored with **patient-grouped K-fold cross-validation**:
  every image receives an out-of-fold prediction from a model that never saw that patient.
  Zero-shot and supervised methods are therefore compared on exactly the same images, and all
  oral-cancer images contribute to cancer recall (a single 15% test split held only three).
* Image embeddings are computed once per model and cached (outputs/cache), so all prompt
  strategies, calibrated variants, probes and few-shot repeats reuse identical features.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils import PROJECT_ROOT, ensure_directories, load_config, set_seed
from src.data_loader import discover_dataset_files, load_smart_om_dataset
from src.sri_lankan_loader import ingest_sri_lankan_dataset
from src.bangladesh_loader import load_bangladesh_dataset
from src.prompt_engineering import build_prompt_templates
from src.features import cached_image_embeddings, load_backend
from src.zero_shot import (
    class_text_embeddings,
    label_free_prior_correction,
    probabilities_to_frame,
    softmax,
    zero_shot_logits,
)
from src.supervised_baseline import (
    out_of_fold_few_shot,
    out_of_fold_probe,
    patient_grouped_folds,
)
from src.evaluation import (
    bootstrap_metric_summary,
    calculate_metrics,
    calculate_multiclass_auroc,
    save_prediction_csv,
    suspicion_ranking,
    wrong_prediction_ranking,
)
from src.visualizations import plot_confusion_matrix, plot_metric_comparison, plot_review_curves

STRATEGIES = ('class_names', 'descriptive_ensemble', 'llm_reviewed')
OUTPUTS = PROJECT_ROOT / 'outputs'


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='OralTriage-VLM experimental pipeline')
    parser.add_argument('--config', type=str, default=str(PROJECT_ROOT / 'configs' / 'config.yaml'))
    parser.add_argument('--dataset-root', type=str, default=str(PROJECT_ROOT / 'data' / 'raw'))
    parser.add_argument('--mode', type=str, choices=['dataset', 'clip', 'biomedclip', 'baseline', 'all'], default='all')
    parser.add_argument(
        '--dataset-format', type=str,
        choices=['auto', 'sri-lankan', 'bangladesh', 'smart-om', 'folder'], default='auto',
    )
    parser.add_argument('--dataset-archive', type=str, default=None)
    parser.add_argument('--few-shot', type=int, nargs='+', default=[1, 5, 10], metavar='SHOTS',
                        help='Labelled examples per class for few-shot probes (default: 1 5 10).')
    parser.add_argument('--few-shot-repeats', type=int, default=10,
                        help='Independent random draws per few-shot setting (default: 10).')
    parser.add_argument('--cv-folds', type=int, default=5, help='Patient-grouped folds for probes.')
    parser.add_argument('--bootstrap-samples', type=int, default=1000)
    parser.add_argument('--batch-size', type=int, default=32)
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def load_frame(args, config) -> pd.DataFrame:
    dataset_root = Path(args.dataset_root)
    if not dataset_root.exists():
        raise SystemExit(f'Dataset not found: {dataset_root}\nPlace SMART-OM or a compatible dataset under data/raw.')
    class_map = config['dataset']['class_map']
    fmt = args.dataset_format
    archive = args.dataset_archive
    if fmt == 'auto' and (dataset_root / 'SMART-OM.zip').exists():
        fmt, archive = 'smart-om', archive or str(dataset_root / 'SMART-OM.zip')
    args.dataset_format = fmt

    if fmt == 'smart-om':
        if not archive:
            raise SystemExit('--dataset-archive is required for --dataset-format smart-om.')
        frame = load_smart_om_dataset(archive, PROJECT_ROOT / 'data' / 'processed' / 'smart_om')
    elif fmt == 'bangladesh':
        if not archive:
            raise SystemExit('--dataset-archive is required for --dataset-format bangladesh.')
        frame = load_bangladesh_dataset(archive, PROJECT_ROOT / 'data' / 'processed' / 'bangladesh')
    elif fmt == 'sri-lankan' or (
        fmt == 'auto' and (dataset_root / 'Images.zip').exists() and any(dataset_root.glob('*Imagewise*.csv'))
    ):
        frame = ingest_sri_lankan_dataset(dataset_root, dataset_root / 'images')
    else:
        frame = discover_dataset_files(dataset_root, class_map)

    if frame.empty:
        raise SystemExit('No valid labelled images were discovered. Check data/raw and data/README.md.')
    frame = frame[frame['is_valid']].copy()
    if fmt in ('auto', 'folder', 'sri-lankan'):
        frame = frame[frame['label'].isin(class_map.keys())].copy()
    if frame.empty:
        raise SystemExit('No valid labelled images were discovered. Check data/raw and data/README.md.')

    # Images without a patient ID become their own group (cannot leak across folds by patient).
    patient = frame.get('patient_id', pd.Series('unknown', index=frame.index)).astype(str)
    missing = patient.eq('unknown') | patient.eq('nan')
    patient = patient.where(~missing, 'image_' + frame.index.astype(str))
    frame['group'] = patient
    return frame.reset_index(drop=True)


def class_order(frame: pd.DataFrame, config) -> list[str]:
    observed = set(frame['label'])
    labels = [label for label in config['labels']['class_order'] if label in observed]
    return labels + sorted(observed - set(labels))


def write_cv_report(frame, labels, folds, args, config) -> None:
    groups = frame['group'].to_numpy()
    fold_rows = []
    for index, (train_index, test_index) in enumerate(folds):
        overlap = set(groups[train_index]) & set(groups[test_index])
        fold_rows.append({
            'fold': index,
            'n_train': int(len(train_index)),
            'n_test': int(len(test_index)),
            'patient_overlap': len(overlap),
            'test_class_counts': frame.iloc[test_index]['label'].value_counts().to_dict(),
        })
    report = {
        'seed': config['training']['seed'],
        'dataset_format': args.dataset_format,
        'n_images': int(len(frame)),
        'n_patient_groups': int(frame['group'].nunique()),
        'class_order': labels,
        'class_counts': frame['label'].value_counts().to_dict(),
        'zero_shot_evaluation': 'all labelled images (no training involved)',
        'probe_evaluation': f'out-of-fold, {len(folds)}-fold StratifiedGroupKFold by patient',
        'folds': fold_rows,
        'max_patient_overlap': max(row['patient_overlap'] for row in fold_rows),
    }
    (OUTPUTS / 'reports' / 'cv_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('n_images', 'n_patient_groups', 'class_counts', 'max_patient_overlap')}))


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------

class Recorder:
    def __init__(self, frame: pd.DataFrame, labels: list[str], args, seed: int) -> None:
        self.frame = frame
        self.labels = labels
        self.args = args
        self.seed = seed
        self.results: dict = {}
        self.summary_rows: list[dict] = []
        self.error_curves: dict = {}
        self.suspicion_curves: dict = {}

    def evaluate(self, name: str, probabilities: np.ndarray, family: str, save: bool = True, extra=None) -> dict:
        predictions = probabilities_to_frame(
            self.frame['image_path'], self.labels, probabilities, y_true=self.frame['label'],
        )
        predictions.insert(2, 'patient_group', self.frame['group'].to_numpy())
        y_true = predictions['y_true'].tolist()
        y_pred = predictions['predicted_label'].tolist()
        metrics = calculate_metrics(y_true, y_pred, self.labels)
        if not save:  # intermediate few-shot draw: point metrics only
            return {'metrics': metrics}
        metrics['macro_auroc_ovr'] = calculate_multiclass_auroc(y_true, probabilities, self.labels)
        metrics['bootstrap'] = bootstrap_metric_summary(
            y_true, y_pred, self.labels, self.args.bootstrap_samples, self.seed,
            groups=self.frame['group'].to_numpy(),
        )
        metrics['bootstrap']['resampling_unit'] = 'patient'
        metrics['prediction_distribution'] = predictions['predicted_label'].value_counts().to_dict()
        metrics['suspicion'] = suspicion_ranking(predictions)
        metrics['family'] = family
        if extra:
            metrics.update(extra)
        triage = wrong_prediction_ranking(predictions)
        self.results[name] = metrics
        self.results[f'{name}_triage'] = triage
        save_prediction_csv(predictions, OUTPUTS / 'predictions' / f'{name}.csv')
        plot_confusion_matrix(
            np.asarray(metrics['confusion_matrix']), self.labels,
            OUTPUTS / 'figures' / f'{name}_confusion_matrix.png',
        )
        self._summarise(name, family, metrics, triage)
        return {'metrics': metrics, 'triage': triage}

    def _summarise(self, name, family, metrics, triage) -> None:
        boot = metrics['bootstrap'].get('balanced_accuracy', {})
        suspicion = metrics.get('suspicion', {})
        row = {
            'experiment': name,
            'family': family,
            'balanced_accuracy': metrics['balanced_accuracy'],
            'bacc_ci_low': boot.get('lower'),
            'bacc_ci_high': boot.get('upper'),
            'macro_f1': metrics['macro_f1'],
            'macro_auroc_ovr': metrics['macro_auroc_ovr'],
        }
        for label in self.labels:
            row[f'recall::{label}'] = metrics['per_class'][label]['recall']
        signal = triage.get('signals', {}).get('low_confidence', {})
        row['error_detection_auroc'] = signal.get('error_detection_auroc')
        row['error_recall@10%'] = signal.get('error_recall_at_budget', {}).get('10pct')
        for key in ('suspicious', 'oral_cancer'):
            if key in suspicion:
                row[f'{key}_auroc'] = suspicion[key]['auroc']
                row[f'{key}_recall@20%'] = suspicion[key]['recall_at_budget']['20pct']
        if 'few_shot_repeats' in metrics:
            row['bacc_repeat_std'] = metrics['few_shot_repeats']['balanced_accuracy']['std']
        self.summary_rows.append(row)
        if family != 'few-shot' and not name.endswith('_calibrated'):
            self.error_curves[name] = triage['curve_low_confidence']
            if 'suspicious' in suspicion:
                self.suspicion_curves[name] = suspicion['suspicious']['curve']


# ---------------------------------------------------------------------------
# Experiments
# ---------------------------------------------------------------------------

def run_zero_shot(backend, features, recorder: Recorder) -> None:
    for strategy in STRATEGIES:
        prompts = build_prompt_templates(strategy, recorder.labels)
        logits = zero_shot_logits(features, class_text_embeddings(backend, prompts), backend.logit_scale)
        recorder.evaluate(f'{backend.name}_{strategy}', softmax(logits), 'zero-shot',
                          extra={'prompts': prompts})
        recorder.evaluate(f'{backend.name}_{strategy}_calibrated',
                          softmax(label_free_prior_correction(logits)), 'zero-shot',
                          extra={'prompts': prompts, 'label_free_prior_correction': True})
        print(f"[{backend.name}] {strategy:22s} bacc raw={recorder.results[f'{backend.name}_{strategy}']['balanced_accuracy']:.3f}"
              f" calibrated={recorder.results[f'{backend.name}_{strategy}_calibrated']['balanced_accuracy']:.3f}")


def run_probes(backend, features, recorder: Recorder, folds_seed: int) -> None:
    frame, labels, args = recorder.frame, recorder.labels, recorder.args
    y = frame['label'].to_numpy()
    groups = frame['group'].to_numpy()
    probabilities, chosen_c = out_of_fold_probe(features, y, groups, labels, args.cv_folds, folds_seed)
    name = f'{backend.name}_linear_probe'
    recorder.evaluate(name, probabilities, 'supervised', extra={'chosen_C_per_fold': chosen_c})
    print(f"[{backend.name}] linear probe (all labels) bacc={recorder.results[name]['balanced_accuracy']:.3f}")

    for shots in sorted(set(args.few_shot or [])):
        runs = []
        for probs in out_of_fold_few_shot(features, y, groups, labels, shots, args.few_shot_repeats,
                                          args.cv_folds, folds_seed):
            runs.append((probs, recorder.evaluate('', probs, 'few-shot', save=False)))
        baccs = np.array([run[1]['metrics']['balanced_accuracy'] for run in runs])
        f1s = np.array([run[1]['metrics']['macro_f1'] for run in runs])
        recalls = {
            label: [run[1]['metrics']['per_class'][label]['recall'] for run in runs] for label in labels
        }
        representative = int(np.argsort(baccs)[len(baccs) // 2])  # median draw
        summary = {
            'repeats': len(runs),
            'balanced_accuracy': {'mean': float(baccs.mean()), 'std': float(baccs.std()),
                                  'min': float(baccs.min()), 'max': float(baccs.max())},
            'macro_f1': {'mean': float(f1s.mean()), 'std': float(f1s.std())},
            'per_class_recall_mean': {label: float(np.mean(values)) for label, values in recalls.items()},
            'representative_repeat': representative,
            'note': 'Top-level metrics, triage and confusion matrix are from the median-balanced-accuracy draw.',
        }
        name = f'{backend.name}_linear_probe_{shots}shot'
        recorder.evaluate(name, runs[representative][0], 'few-shot', extra={'few_shot_repeats': summary})
        print(f'[{backend.name}] {shots:>2}-shot probe bacc={baccs.mean():.3f} ± {baccs.std():.3f} over {len(runs)} draws')


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def write_summary(recorder: Recorder) -> None:
    summary = pd.DataFrame(recorder.summary_rows)
    summary.to_csv(OUTPUTS / 'metrics' / 'summary.csv', index=False)

    def fmt(value, pct=False):
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return '–'
        return f'{value:.1%}' if pct else f'{value:.3f}'

    labels = recorder.labels
    short = {'Healthy': 'Healthy', 'Variations from Normal': 'Variation',
             'Oral Potentially Malignant Disorders': 'OPMD', 'Oral Cancer': 'Cancer'}
    header = (['Experiment', 'Bal. acc (95% CI)', 'Macro-F1']
              + [f'Recall {short.get(label, label)}' for label in labels]
              + ['Error AUROC', 'Errors @10%', 'Suspicious AUROC', 'Suspicious @20%', 'Cancer @20%'])
    lines = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    for row in recorder.summary_rows:
        bacc = f"{row['balanced_accuracy']:.3f} ({fmt(row['bacc_ci_low'])}–{fmt(row['bacc_ci_high'])})"
        if 'bacc_repeat_std' in row:
            bacc += f" ±{row['bacc_repeat_std']:.3f} sd"
        cells = ([row['experiment'], bacc, fmt(row['macro_f1'])]
                 + [fmt(row[f'recall::{label}'], pct=True) for label in labels]
                 + [fmt(row.get('error_detection_auroc')), fmt(row.get('error_recall@10%'), pct=True),
                    fmt(row.get('suspicious_auroc')), fmt(row.get('suspicious_recall@20%'), pct=True),
                    fmt(row.get('oral_cancer_recall@20%'), pct=True)])
        lines.append('| ' + ' | '.join(cells) + ' |')

    counts = recorder.frame['label'].value_counts().to_dict()
    text = f"""# OralTriage-VLM results summary

Images: {len(recorder.frame)} from {recorder.frame['group'].nunique()} patient groups. Class counts: {counts}.

* **Zero-shot** rows are scored on every image. `_calibrated` rows apply a label-free prior
  correction (each class's mean logit over the unlabelled pool is subtracted; no labels used).
* **Supervised / few-shot** rows are out-of-fold predictions from {recorder.args.cv_folds}-fold
  patient-grouped cross-validation. Few-shot rows show the median of {recorder.args.few_shot_repeats}
  random draws; `± sd` is the spread across draws.
* 95% CIs resample whole patients ({recorder.args.bootstrap_samples} bootstrap samples). Chance balanced accuracy is {1 / len(labels):.3f}.
* **Error AUROC**: how well low confidence separates wrong from right predictions (0.5 = useless).
  **Errors @10%**: share of all wrong predictions found by reviewing the 10% least-confident images (random order finds 10%).
* **Suspicious AUROC / @20%**: ranking by P(OPMD)+P(cancer), the share of OPMD + cancer images found in the
  first 20% of the queue (random order finds 20%). **Cancer @20%**: the same for oral cancer alone.

{chr(10).join(lines)}

Figures: `outputs/figures/balanced_accuracy_comparison.png`, `error_review_curves.png`,
`suspicion_review_curves.png`, and one confusion matrix per experiment.
"""
    (OUTPUTS / 'reports' / 'results_summary.md').write_text(text, encoding='utf-8')

    comparison_rows = [
        {'name': row['experiment'], 'estimate': row['balanced_accuracy'],
         'lower': row['bacc_ci_low'], 'upper': row['bacc_ci_high'],
         'family': 'zero-shot' if row['family'] == 'zero-shot' else 'trained'}
        for row in recorder.summary_rows
    ]
    plot_metric_comparison(comparison_rows, OUTPUTS / 'figures' / 'balanced_accuracy_comparison.png',
                           chance=1 / len(labels))
    if recorder.error_curves:
        plot_review_curves(recorder.error_curves, OUTPUTS / 'figures' / 'error_review_curves.png',
                           'Do low-confidence images contain the errors?', 'Share of wrong predictions found')
    if recorder.suspicion_curves:
        plot_review_curves(recorder.suspicion_curves, OUTPUTS / 'figures' / 'suspicion_review_curves.png',
                           'Do OPMD / cancer images reach the expert first?', 'Share of OPMD + cancer images found')


def main() -> None:
    args = parse_args()
    if args.bootstrap_samples < 1:
        raise SystemExit('--bootstrap-samples must be at least 1.')
    if args.few_shot and any(shots < 1 for shots in args.few_shot):
        raise SystemExit('--few-shot values must be at least 1.')
    config = load_config(args.config)
    seed = config['training']['seed']
    set_seed(seed)
    ensure_directories([OUTPUTS / name for name in ('figures', 'metrics', 'predictions', 'reports', 'cache')])
    print(f"Loaded configuration for {config['project']['name']}")

    frame = load_frame(args, config)
    labels = class_order(frame, config)
    print(f'Classes: {labels}')
    if labels == ['Cancer', 'Non-Cancer']:
        print('Note: binary cancer/non-cancer labels only; non-cancer is not equivalent to healthy or OPMD.')
    folds = patient_grouped_folds(frame['label'].to_numpy(), frame['group'].to_numpy(), args.cv_folds, seed)
    write_cv_report(frame, labels, folds, args, config)
    if args.mode == 'dataset':
        return

    recorder = Recorder(frame, labels, args, seed)
    backends = {'clip': ['clip'], 'biomedclip': ['biomedclip'], 'baseline': ['clip', 'biomedclip'],
                'all': ['clip', 'biomedclip']}[args.mode]
    for backend_name in backends:
        backend = load_backend(backend_name, config)
        features = cached_image_embeddings(backend, frame['image_path'].tolist(), OUTPUTS / 'cache',
                                           batch_size=args.batch_size)
        if args.mode in ('all', backend_name):
            run_zero_shot(backend, features, recorder)
        if args.mode in ('all', 'baseline'):
            run_probes(backend, features, recorder, seed)

    metrics_path = OUTPUTS / 'metrics' / 'experiment_results.json'
    metrics_path.write_text(json.dumps(recorder.results, indent=2, default=float), encoding='utf-8')
    write_summary(recorder)
    print(f'Results written to {metrics_path}')
    print(f"Summary table: {OUTPUTS / 'reports' / 'results_summary.md'}")


if __name__ == '__main__':
    main()
