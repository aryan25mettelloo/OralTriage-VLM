from __future__ import annotations

from typing import Dict


DEFAULT_CLASS_LABELS = [
    'Healthy',
    'Variations from Normal',
    'Oral Potentially Malignant Disorders',
    'Oral Cancer',
]

PROMPT_STRATEGIES = {
    'class_names': {
        'Healthy': ['healthy oral mucosa'],
        'Variations from Normal': ['normal variations of oral mucosa'],
        'Oral Potentially Malignant Disorders': ['oral potentially malignant disorder'],
        'Oral Cancer': ['oral cancer lesion'],
        'Cancer': ['oral cancer'],
        'Non-Cancer': ['non-cancerous oral cavity image'],
    },
    'descriptive_ensemble': {
        'Healthy': [
            'a clinical photograph of healthy pink oral mucosa',
            'normal oral mucosa without a focal lesion',
            'an intraoral photograph showing no suspicious lesion',
        ],
        'Variations from Normal': [
            'a benign variation from normal oral mucosa',
            'normal anatomical pigmentation, fissures, or other benign variation',
            'a non-cancerous variation of the oral mucosa',
        ],
        'Oral Potentially Malignant Disorders': [
            'a white patch on the oral mucosa suggestive of leukoplakia',
            'a red or red-and-white patch suggestive of erythroplakia',
            'a persistent plaque or lesion with features of an oral potentially malignant disorder',
        ],
        'Oral Cancer': [
            'an ulcerated lesion with irregular margins',
            'an indurated and irregular oral cancer lesion',
            'a suspicious oral malignant lesion with tissue breakdown',
        ],
        'Cancer': [
            'a clinical oral photograph labelled as oral cancer',
            'an oral cavity image with a malignant lesion',
            'an oral cancer lesion with abnormal tissue changes',
        ],
        'Non-Cancer': [
            'a clinical oral photograph labelled as non-cancer',
            'an oral cavity image without a cancer diagnosis',
            'a non-malignant oral cavity finding',
        ],
    },
    'llm_reviewed': {
        'Healthy': [
            'a smartphone photograph of intact, pink oral mucosa without ulcers or suspicious plaques',
            'normal oral cavity appearance with uniform mucosal texture',
        ],
        'Variations from Normal': [
            'a clinically benign anatomical variation of the oral mucosa',
            'reversible or benign normal-variant pigmentation or surface variation',
        ],
        'Oral Potentially Malignant Disorders': [
            'a persistent white patch on the lateral tongue or other oral mucosa, clinically suggestive of leukoplakia',
            'a persistent red or mixed red-and-white lesion suggestive of erythroplakia or another OPMD',
        ],
        'Oral Cancer': [
            'a persistent ulcerated oral lesion with irregular or rolled borders',
            'a firm, irregular malignant oral lesion with necrosis or induration',
        ],
        'Cancer': [
            'an oral cavity image consistent with the dataset category cancer',
            'a suspicious oral lesion with malignant appearance',
        ],
        'Non-Cancer': [
            'an oral cavity image consistent with the dataset category non-cancer',
            'a non-malignant oral finding that is not labelled as cancer',
        ],
    },
}


def build_prompt_templates(
    strategy_name: str,
    class_labels: list[str] | None = None,
) -> Dict[str, list[str]]:
    if strategy_name not in PROMPT_STRATEGIES:
        raise ValueError(f'Unknown prompt strategy: {strategy_name}')
    prompts = PROMPT_STRATEGIES[strategy_name]
    if class_labels is None:
        class_labels = DEFAULT_CLASS_LABELS
    missing = set(class_labels) - prompts.keys()
    if missing:
        raise ValueError(f'No prompts for classes: {sorted(missing)}')
    return {label: prompts[label] for label in class_labels}


def build_prompt_matrix() -> Dict[str, Dict[str, list[str]]]:
    return PROMPT_STRATEGIES
