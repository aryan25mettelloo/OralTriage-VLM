from src.prompt_engineering import build_prompt_templates


def test_all_prompt_strategies_cover_four_classes():
    for strategy in ('class_names', 'descriptive_ensemble', 'llm_reviewed'):
        prompts = build_prompt_templates(strategy)
        assert set(prompts) == {
            'Healthy',
            'Variations from Normal',
            'Oral Potentially Malignant Disorders',
            'Oral Cancer',
        }
        assert all(prompts[class_name] for class_name in prompts)


def test_prompt_builder_selects_binary_dataset_classes():
    prompts = build_prompt_templates(
        'class_names',
        ['Cancer', 'Non-Cancer'],
    )
    assert set(prompts) == {'Cancer', 'Non-Cancer'}
