from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image
import streamlit as st

from src.biomedclip_model import BiomedCLIPZeroShotModel
from src.prompt_engineering import build_prompt_templates
from src.utils import PROJECT_ROOT

st.set_page_config(
    page_title='OralTriage-VLM',
    page_icon=':material/biotech:',
    layout='wide',
)


@st.cache_data
def load_experiment_results(modified_at: int) -> dict:
    path = PROJECT_ROOT / 'outputs' / 'metrics' / 'experiment_results.json'
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))


@st.cache_resource
def load_model(choice: str):
    if choice == 'CLIP':
        from src.clip_model import CLIPZeroShotModel

        model = CLIPZeroShotModel()
    else:
        model = BiomedCLIPZeroShotModel()
    model.load()
    return model


st.title('OralTriage-VLM', icon=':material/biotech:')
st.caption(
    'Zero-shot classification of oral photographs with clinically informed prompts, '
    'evaluated alongside a frozen-CLIP linear-probe baseline.'
)
st.warning(
    'Experimental research prototype. Predictions are similarity-derived scores, not calibrated clinical probabilities or diagnoses.',
    icon=':material/health_and_safety:',
)


with st.sidebar:
    st.markdown('**Analysis settings**')
    model_choice = st.segmented_control(
        'Vision-language model',
        options=['CLIP', 'BiomedCLIP'],
        default='CLIP',
    )
    strategy = st.selectbox(
        'Prompt strategy',
        ['class_names', 'descriptive_ensemble', 'llm_reviewed'],
        format_func=lambda value: {
            'class_names': 'Class-name prompts',
            'descriptive_ensemble': 'Clinical prompt ensemble',
            'llm_reviewed': 'LLM-drafted prompts (not clinically validated)',
        }[value],
    )
    st.divider()
    st.markdown('**Study components**')
    st.caption('CLIP + BiomedCLIP · 3 prompt strategies')
    st.caption('Balanced accuracy · per-class recall · confusion matrices')
    st.caption('CLIP linear probe · confidence-ranking triage')


triage_tab, results_tab, methodology_tab, brief_tab = st.tabs([
    'Triage workspace',
    'Experiment results',
    'Methodology',
    'Project brief',
])


with triage_tab:
    col_upload, col_result = st.columns([1.1, 1], gap='large')

    with col_upload:
        with st.container(border=True):
            st.subheader('Image intake', divider='gray')
            st.caption('Upload a clear intraoral photograph for preliminary model review.')
            uploaded_file = st.file_uploader(
                'Oral cavity image',
                type=['png', 'jpg', 'jpeg'],
                label_visibility='collapsed',
            )

            labels = [
                'Healthy',
                'Variations from Normal',
                'Oral Potentially Malignant Disorders',
                'Oral Cancer',
            ]
            prompt_templates = build_prompt_templates(strategy, labels)
            with st.expander('View the selected clinical prompt set'):
                for label, prompts in prompt_templates.items():
                    st.markdown(f'**{label}**')
                    for prompt in prompts:
                        st.markdown(f'- {prompt}')

            if uploaded_file is not None:
                image = Image.open(uploaded_file).convert('RGB')
                st.image(image, caption='Case preview', width='stretch', alt='Uploaded oral cavity photograph')
                # Analyse straight away; cache per image + settings so reruns don't re-score.
                run_analysis = True
            else:
                st.info(
                    'Supported formats: PNG, JPG, or JPEG.',
                    icon=':material/upload_file:',
                )
                run_analysis = False

    with col_result:
        with st.container(border=True):
            st.subheader('Model output', divider='gray')
            if uploaded_file is None:
                st.markdown(
                    'Upload an image to begin analysis.',
                )
                st.metric('Analysis status', 'Awaiting input')
            elif run_analysis:
                try:
                    cache_key = (uploaded_file.file_id, model_choice, strategy)
                    if st.session_state.get('prediction_key') != cache_key:
                        temp_path = PROJECT_ROOT / 'outputs' / 'uploaded_image.png'
                        temp_path.parent.mkdir(parents=True, exist_ok=True)
                        image.save(temp_path)
                        with st.spinner('Analysing image...'):
                            model = load_model(model_choice)
                            st.session_state['predictions'] = model.predict(
                                [temp_path],
                                prompt_templates,
                            )
                        st.session_state['prediction_key'] = cache_key
                    predictions = st.session_state['predictions']

                    best = predictions.loc[predictions['score'].idxmax()]
                    top_label = str(best['predicted_label'])
                    st.markdown('#### Quick report')
                    if top_label == 'Healthy':
                        st.success('**HEALTHY** — no lesion pattern detected.', icon=':material/check_circle:')
                    elif top_label == 'Variations from Normal':
                        st.info(
                            '**NORMAL** — appears to be a benign variation of normal anatomy.',
                            icon=':material/info:',
                        )
                    else:
                        st.error(
                            f'**ABNORMAL** — features suggest *{top_label}*. '
                            'Refer for specialist clinical examination.',
                            icon=':material/warning:',
                        )
                    st.caption('Screening aid only — not a diagnosis.')
                    st.metric(
                        'Highest-ranked class',
                        str(best['predicted_label']),
                        f"{float(best['confidence']):.1%} similarity score",
                        border=True,
                    )
                    uncertainty_cols = st.columns(2)
                    uncertainty_cols[0].metric(
                        'Predictive entropy',
                        f"{float(best['entropy']):.3f}",
                        'Lower is more concentrated',
                        border=True,
                    )
                    uncertainty_cols[1].metric(
                        'Top-2 margin',
                        f"{float(best['margin']):.3f}",
                        'Higher is more separated',
                        border=True,
                    )
                    st.caption(
                        'Confidence is a softmax similarity score. It is not a calibrated probability.'
                    )

                    ranking = predictions.copy()
                    ranking['Class'] = ranking['label']
                    ranking['Similarity score'] = ranking['score'].astype(float)
                    ranking = ranking.sort_values('Similarity score', ascending=False)
                    st.subheader('Class ranking')
                    st.bar_chart(
                        ranking.set_index('Class')['Similarity score'],
                        horizontal=True,
                        alt='Ranked similarity scores for oral lesion classes',
                    )
                    st.dataframe(
                        ranking[['Class', 'Similarity score']].style.format(
                            {'Similarity score': '{:.3f}'}
                        ),
                        hide_index=True,
                        alt='Zero-shot similarity scores by class',
                    )
                except Exception as exc:
                    st.error(
                        f'Model inference failed: {exc}',
                        icon=':material/error:',
                    )
            else:
                st.markdown('The image is ready for analysis.')
                st.metric('Analysis status', 'Ready')
                st.caption('Select “Run zero-shot triage” to generate a ranking.')


with results_tab:
    results_path = PROJECT_ROOT / 'outputs' / 'metrics' / 'experiment_results.json'
    results_mtime = results_path.stat().st_mtime_ns if results_path.exists() else 0
    results = load_experiment_results(results_mtime)
    report_path = PROJECT_ROOT / 'outputs' / 'reports' / 'final_project_report.md'
    presentation_path = PROJECT_ROOT / 'outputs' / 'reports' / 'OralTriage-VLM_Final_Presentation.pptx'
    with st.container(horizontal=True):
        if report_path.exists():
            st.download_button(
                'Download final report',
                report_path.read_bytes(),
                file_name='OralTriage-VLM_Final_Report.md',
                mime='text/markdown',
                icon=':material/download:',
                width='stretch',
            )
        if presentation_path.exists():
            st.download_button(
                'Download final presentation',
                presentation_path.read_bytes(),
                file_name='OralTriage-VLM_Final_Presentation.pptx',
                mime='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                icon=':material/slideshow:',
                width='stretch',
            )
        if results_path.exists():
            st.download_button(
                'Download metrics JSON',
                results_path.read_bytes(),
                file_name='experiment_results.json',
                mime='application/json',
                icon=':material/data_object:',
                width='stretch',
            )
    if not results:
        st.info('No saved experiment metrics were found. Run the pipeline before reviewing results.')
    else:
        metric_rows = []
        recall_rows = []
        triage_rows = []
        interval_rows = []
        for name, value in results.items():
            if name.endswith('_triage'):
                triage_rows.append({
                    'Experiment': name.replace('_triage', '').replace('_', ' ').title(),
                    'Incorrect cases': value.get('wrong_count'),
                    'Error recall in top 10%': value.get('wrong_review_recall_at_10pct'),
                })
            elif isinstance(value, dict) and 'accuracy' in value:
                class_labels = list(value.get('per_class', {}).keys())
                model_name = 'BiomedCLIP' if name.startswith('biomedclip_') else 'CLIP'
                prompt_name = name.removeprefix('biomedclip_').removeprefix('clip_')
                metric_rows.append({
                    'Experiment': name.replace('_', ' ').title(),
                    'Model': model_name,
                    'Prompt strategy': prompt_name.replace('_', ' ').title(),
                    'Label set': ' / '.join(class_labels),
                    'Accuracy': value['accuracy'],
                    'Balanced accuracy': value['balanced_accuracy'],
                    'Macro F1': value['macro_f1'],
                    'Weighted F1': value['weighted_f1'],
                })
                bootstrap = value.get('bootstrap', {})
                for metric_name in ('balanced_accuracy', 'macro_f1'):
                    interval = bootstrap.get(metric_name)
                    if isinstance(interval, dict):
                        interval_rows.append({
                            'Experiment': name.replace('_', ' ').title(),
                            'Metric': metric_name.replace('_', ' ').title(),
                            'Estimate': interval['estimate'],
                            '95% CI lower': interval['lower'],
                            '95% CI upper': interval['upper'],
                        })
                for label, class_metrics in value.get('per_class', {}).items():
                    recall_rows.append({
                        'Experiment': name.replace('_', ' ').title(),
                        'Class': label,
                        'Recall': class_metrics['recall'],
                    })

        if metric_rows:
            metrics_df = pd.DataFrame(metric_rows)
            st.subheader('Performance (zero-shot: all images; probes: patient-grouped out-of-fold)')
            label_schemas = {
                tuple(row['Label set'].split(' / '))
                for row in metric_rows
            }
            if any(set(schema) == {'Cancer', 'Non-Cancer'} for schema in label_schemas):
                st.warning(
                    'The saved results include a binary Cancer/Non-Cancer experiment. '
                    'These labels do not map to the four-class Healthy, normal variation, '
                    'OPMD, and Oral Cancer task, so interpret them separately.',
                    title='Check the label schema',
                )
            if len(label_schemas) > 1:
                st.info('Saved runs use different label sets. Compare metrics only within the same label schema.')
            with st.container(horizontal=True):
                if len(label_schemas) == 1:
                    best = metrics_df.loc[metrics_df['Balanced accuracy'].idxmax()]
                    st.metric(
                        'Best balanced accuracy in this schema',
                        f"{best['Balanced accuracy']:.1%}",
                        best['Experiment'],
                        border=True,
                    )
                else:
                    st.metric(
                        'Label schemas',
                        str(len(label_schemas)),
                        'Scores not directly comparable',
                        border=True,
                    )
                st.metric(
                    'Experiments evaluated',
                    str(len(metrics_df)),
                    'Saved runs',
                    border=True,
                )
            st.dataframe(
                metrics_df.style.format({
                    'Accuracy': '{:.1%}',
                    'Balanced accuracy': '{:.1%}',
                    'Macro F1': '{:.3f}',
                    'Weighted F1': '{:.3f}',
                }),
                hide_index=True,
                alt='Held-out performance by model, prompt strategy, and label set',
            )

        if interval_rows:
            st.subheader('Bootstrap uncertainty')
            st.caption('Percentile confidence intervals estimated from resampled held-out predictions.')
            interval_df = pd.DataFrame(interval_rows)
            st.dataframe(
                interval_df.style.format({
                    'Estimate': '{:.3f}',
                    '95% CI lower': '{:.3f}',
                    '95% CI upper': '{:.3f}',
                }),
                hide_index=True,
                alt='Bootstrap confidence intervals for held-out performance',
            )

        if recall_rows:
            st.subheader('Per-class recall')
            st.caption('Recall is the fraction of cases in each ground-truth class that the model identified.')
            recalls_df = pd.DataFrame(recall_rows)
            st.dataframe(
                recalls_df.style.format({'Recall': '{:.1%}'}),
                hide_index=True,
                alt='Per-class recall for each saved experiment',
            )

        if triage_rows:
            st.subheader('Confidence-based review ranking')
            st.caption(
                'Images are queued least-confident first. Error recall in the first 10% is the share of all '
                'incorrect predictions found by reviewing that 10% (a random queue finds 10%). '
                'Similarity is not a calibrated probability.'
            )
            triage_df = pd.DataFrame(triage_rows)
            st.dataframe(
                triage_df.style.format({'Error recall in top 10%': '{:.1%}'}),
                hide_index=True,
                alt='How effectively similarity scores rank incorrect predictions for review',
            )

        available_figures = sorted((PROJECT_ROOT / 'outputs' / 'figures').glob('*confusion_matrix.png'))
        if available_figures:
            st.subheader('Confusion matrices')
            figure_choice = st.selectbox(
                'Select experiment',
                available_figures,
                format_func=lambda path: path.stem.replace('_confusion_matrix', '').replace('_', ' ').title(),
            )
            st.image(
                str(figure_choice),
                caption=figure_choice.stem.replace('_', ' ').title(),
                width='stretch',
                alt='Confusion matrix for the selected experiment',
            )


with methodology_tab:
    st.subheader('Study design')
    st.markdown(
        'The primary task compares zero-shot classification of oral photographs using CLIP and '
        'BiomedCLIP. Each model is evaluated with class-name prompts, descriptive prompt ensembles, '
        'and an LLM-drafted, reviewed prompt set. A frozen-CLIP linear probe provides the supervised baseline.'
    )
    left, right = st.columns(2, gap='large')
    with left:
        with st.container(border=True):
            st.subheader('Evaluation')
            st.markdown(
                """
                - Classes: healthy, variations from normal, OPMD, and oral cancer
                - Split: held-out test set; patient-level when metadata permits
                - Metrics: balanced accuracy, per-class recall, and confusion matrix
                - Uncertainty: predictive entropy, top-2 margin, and bootstrap intervals
                - Optional extension: K-shot CLIP linear-probe experiments
                - Triage analysis: whether high similarity scores surface errors early
                """
            )
    with right:
        with st.container(border=True):
            st.subheader('Scope and interpretation')
            st.markdown(
                """
                - Similarity scores are not calibrated probabilities or diagnoses.
                - Binary Cancer/Non-Cancer datasets are not equivalent to the four-class task.
                - Grounding DINO + SAM localisation is a stretch goal and is not reported here.
                - Dataset limitations and class imbalance may affect performance.
                - A qualified clinician must review any image or model output.
                """
            )


with brief_tab:
    st.header('Project C: zero-shot learning')
    st.subheader('Zero-shot triage of oral cavity photographs using vision-language models')
    st.markdown(
        'This study asks whether a pretrained vision-language model can provide useful '
        'initial annotations before task-specific labelled training data exists. The intended '
        'workflow is expert-in-the-loop triage: model suggestions prioritize human review, '
        'and an expert remains responsible for confirming or correcting every annotation.'
    )
    has_four_class_results = any(
        isinstance(value, dict)
        and 'accuracy' in value
        and len(value.get('per_class', {})) == 4
        for value in results.values()
    )
    if has_four_class_results:
        st.success(
            'Four-class results are available. Confirm that the experiment metadata identifies '
            'the SMART-OM dataset and that the split is patient-level before presenting them.',
            title='Four-class experiment detected',
        )
    else:
        st.warning(
            'The saved benchmark is binary Cancer/Non-Cancer. It does not complete the required '
            'four-class evaluation of Healthy, Variations from Normal, OPMD, and Oral Cancer.',
            title='Current dataset scope',
        )
    with st.expander('Research questions and minimum deliverables', expanded=True):
        st.markdown(
            """
            **Research questions**
            - How far do CLIP and BiomedCLIP get without task-specific training?
            - Do clinical descriptive ensembles outperform simple class names?
            - Do model similarity scores rank incorrect predictions for earlier expert review?
            - How does a frozen-CLIP linear probe compare with zero-shot scoring?

            **Required experiments**
            - CLIP and BiomedCLIP, each with class-name, descriptive-ensemble, and LLM-drafted prompts.
            - Balanced accuracy, per-class recall, macro-F1, and confusion matrices.
            - Frozen-CLIP linear-probe baseline and confidence-based error-ranking analysis.
            - Patient-level splits wherever subject identifiers are available.
            """
        )
    with st.expander('Stretch goals and additional analyses'):
        st.markdown(
            """
            - Few-shot CLIP linear probes with 1, 5, and 10 training examples per class.
            - Predictive entropy, top-two margin, and bootstrap confidence intervals.
            - Grounding DINO detections followed by SAM masks, evaluated against expert masks
              using IoU and Dice only when ground truth is available.
            - External or institution-held-out validation.
            """
        )
    with st.expander('Dataset choices and mapping risks'):
        st.markdown(
            """
            | Dataset | Intended use | Important limitation |
            |---|---|---|
            | SMART-OM | Primary four-class evaluation | Public Figshare archive; 2,469 images / 331 subjects; cite authors and verify data terms |
            | Sri Lankan oral cavity dataset | External evaluation and localization | Zenodo record 10664056 is restricted-access; request approval first; “Benign” is not automatically normal variation |
            | SMART Intraoral Images | Anatomical-site and pretraining work | May lack adequate oral-cancer examples |
            | Cairo University dataset | Secondary test or pretraining | Risk labels differ from diagnoses |
            | MeMoSA | Larger data pool | Access and annotation terms must be verified |
            | Bangladesh Multi-Institution | Available binary benchmark | Non-Cancer is not Healthy or OPMD; no patient identifiers |

            Do not combine source labels without a written mapping table, source citation,
            and verification of license, consent, and attribution requirements.
            """
        )
    st.subheader('Suggested three-student split')
    student_cols = st.columns(3)
    student_cols[0].markdown(
        '**Student 1 · prompts and labels**\n\n'
        'Review clinical definitions, draft and clinically review prompt sets, map source labels, '
        'and document ambiguity against trusted references.'
    )
    student_cols[1].markdown(
        '**Student 2 · models and evaluation**\n\n'
        'Run CLIP and BiomedCLIP, maintain reproducible splits, compute balanced metrics, recall, '
        'confusion matrices, and compare prompt strategies.'
    )
    student_cols[2].markdown(
        '**Student 3 · baseline and triage**\n\n'
        'Run frozen and few-shot linear probes, analyze error ranking and uncertainty, and lead '
        'the localization stretch goal when annotated masks are available.'
    )
    st.subheader('Interpretation checklist')
    st.markdown(
        """
        - A correct image-level score does not establish patient-level or institution-level generalization.
        - Do not compare results across incompatible label schemas.
        - Report per-class recall, especially for cancer, rather than overall accuracy alone.
        - Similarity, entropy, and margin are model scores—not clinical probabilities.
        - Prompt wording can materially change the predicted class.
        - This research prototype is not a diagnosis, screening, or treatment tool.
        """
    )

