# Dataset folder

Place the dataset inside this directory according to the project configuration.

Recommended structure:

```text
data/
  raw/
    SMART-OM/
      Healthy/
      Variations from Normal/
      Oral Potentially Malignant Disorders/
      Oral Cancer/
```

If the dataset is not yet available, download it from the official SMART-OM repository and place it under `data/raw`.

The public Figshare archive is available at
https://doi.org/10.6084/m9.figshare.31341790.v1 (about 1 GB). The dataset record lists
2,469 images from 331 subjects across Normal, Variation from Normal, OPMD, and Oral Cancer.
Use it via the archive-aware loader rather than unpacking every annotated variant:

```powershell
python main.py --dataset-format smart-om --dataset-archive "C:\path\to\SMART-OM.zip" --mode all
```

The dataset record does not specify a license in its API metadata. Confirm the authors' terms
before redistributing the archive or derived annotations.

Rules:
- Do not invent labels or file paths.
- Use the configuration in `configs/config.yaml` to adapt class names and folder mappings.
- Support alternative dataset sources by updating the mappings rather than merging datasets silently.
- Keep the raw dataset separate from processed outputs.

## Sri Lankan Zenodo dataset

The PDF names Zenodo record `10664056` as the open fallback. Its files are currently access-restricted,
so they must be downloaded and placed locally after approval:

```text
data/raw/
  Images.zip
  Imagewise_data.csv
  Patientwise_data.csv
  Annotation.json
```

Run:

```powershell
python main.py --dataset-format sri-lankan --dataset-root data/raw --mode all
```

Class mapping is explicit:

| Sri Lankan label | Project C label |
|---|---|
| Healthy | Healthy |
| Benign | Variations from Normal (best available approximation) |
| OPMD | Oral Potentially Malignant Disorders |
| Oral cancer / OCA | Oral Cancer |

## Bangladesh Multi-Institution dataset

The user-provided `Dataset 1.zip` contains four institution folders, each with `Cancer` and
`Non_Cancer` subfolders. It has 800 images in total. Run the independent binary experiment with:

```powershell
python main.py --dataset-format bangladesh --dataset-archive "C:\Aryan\masters\Dataset 1.zip" --mode all
```

The loader extracts images to `data/processed/bangladesh`, maps only the two supplied labels, and
does not convert Non-Cancer to Healthy, benign, or OPMD. The archive has no patient metadata; the
current split is stratified by image, so it cannot guarantee patient-level separation. Confirm the
dataset's attribution and usage terms before publication or redistribution.
