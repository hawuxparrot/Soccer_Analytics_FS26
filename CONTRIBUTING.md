# Contributing Guidelines

This project analyses soccer match data using StatsBomb and SkillCorner event files. The codebase is shared across three independent analyses. Read this document before opening a pull request or adding new files — it defines where everything goes and why.

---

## Getting Started

```bash
# Clone and install the shared library in editable mode
pip install -e .

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/
```

`pip install -e .` makes the `src/` package importable from anywhere in the project without adding path hacks to your scripts.

---

## Repository Structure

```
project/
├── analyses/
│   ├── 01/                 # Entry-point scripts and notebooks for analysis 1
│   ├── 02/                 # Entry-point scripts and notebooks for analysis 2
│   └── 03/                 # Entry-point scripts and notebooks for analysis 3
├── data/
│   ├── raw/                # Original, immutable data — never edit files here
│   ├── interim/            # Cleaned or merged intermediate files
│   └── processed/          # Final analysis-ready datasets
├── docs/                   # Write-ups, data dictionaries, reproduction notes
├── notebooks/
│   └── exploration/        # Exploratory notebooks (numbered, e.g. 01_eda.ipynb)
├── results/
│   ├── figures/            # Generated plots and visualizations
│   ├── models/             # Trained models and scalers (gitignored)
│   └── reports/            # Output CSVs and final write-ups
├── src/
│   ├── data/               # Data loading and preprocessing utilities
│   ├── features/           # Feature extraction and transformation logic
│   ├── models/             # Model training, evaluation, and prediction
│   └── visualization/      # Plotting and visualization helpers
├── tests/                  # Unit and integration tests
├── snippets/               # Scratch scripts — not part of any formal pipeline
├── .gitignore
├── README.md
├── CONTRIBUTING.md
├── requirements.txt
└── setup.py
```

---

## Rules

### Data

- **`data/raw/` is read-only.** Never modify files here. All transformations write to `interim/` or `processed/`.
- `data/interim/` holds cleaned or merged intermediate files. `data/processed/` holds final analysis-ready datasets.
- Large data files (> 50 MB) must be added to `.gitignore`. Document how to obtain them in `docs/`.
- Use descriptive filenames: `matches_2024_kpl.csv`, not `data2.csv`.

### Analyses (`analyses/`)

- Each analysis lives in its own numbered subfolder: `01/`, `02/`, `03/`.
- The folder is self-contained: entry-point scripts, analysis-specific notebooks, and any config files all go here.
- Scripts in `analyses/` may import from `src/`. The dependency flows one way — `src/` never imports from `analyses/`.
- Outputs go to `results/figures/` (plots), `data/processed/` or `data/interim/` (reusable tables), or `results/reports/` (final prose only), not inside the analysis folder.

### Shared Code (`src/`)

- `src/` is a shared library. Reusable functions and classes only — no analysis runners, no hardcoded study-specific logic.
- Scripts may expose a command-line interface using `argparse` and `if __name__ == "__main__": main()`, but the core logic must live in importable functions so it can be tested and reused.
- Every subdirectory in `src/` must have an `__init__.py`.
- All public functions must have docstrings describing parameters, return values, and any side effects.

### Docs (`docs/`)

- Store methodology write-ups, data dictionaries, and notes on how to obtain or reproduce data here.
- Write-ups that accompany a specific analysis output belong in `docs/`, not at the project root.

### Scratch Scripts (`snippets/`)

- One-off scripts that are not part of any formal analysis pipeline.
- Nothing in `snippets/` should be imported by `src/` or `analyses/`.
- If a snippet grows into something reusable, move the logic into `src/` and the entry point into `analyses/`.

### Notebooks

- All notebooks live under `notebooks/exploration/` and must be prefixed with a two-digit number: `01_passes.ipynb`, `02_feature_exploration.ipynb`.
- Notebooks are for exploration only. Once logic matures, refactor it into `src/`.
- **Clear all outputs before committing:** `jupyter nbconvert --clear-output --inplace notebook.ipynb`

### Results

- Use descriptive names: `results/figures/pca_player_clusters.png`, not `plot1.png`.
- Organize by role: `data/processed/` for analysis-ready datasets reused across scripts; `data/interim/` for regenerable model/cluster pipeline outputs; `results/figures/` for plots; `results/reports/` for final write-ups (not bulk CSV data); `results/models/` for trained artifacts. Subdirectories are encouraged (e.g. `data/processed/playstyle/`).
- `results/models/` is gitignored. Document how to reproduce any saved model in `docs/`.
- Generic numbered names like `analysis1/` are not allowed. Use meaningful names.

### Git Practices

- Write clear commit messages: `add pass completion feature extraction`, not `update`.
- One logical change per commit.
- Never commit secrets, credentials, or API keys.
- The following are gitignored and must stay that way: `data/**`, `*.pkl`, `*.h5`, `*.joblib`, `results/models/**`. Add any other large binary files to `.gitignore` before staging.

### Dependencies

- Pin all versions in `requirements.txt`: `numpy==1.26.4`, not just `numpy`.
- Update `requirements.txt` immediately after adding a new package.
- `setup.py` is present for editable installs (`pip install -e .`), making `src/` importable as a package.

### Tests

- Write tests for all non-trivial logic in `src/`.
- Run the full suite before pushing: `pytest tests/`.

---

## Naming Conventions

| Item             | Convention    | Example                    |
|------------------|---------------|----------------------------|
| Files & folders  | `snake_case`  | `build_features.py`        |
| Functions        | `snake_case`  | `get_player_features()`    |
| Classes          | `PascalCase`  | `MatchParser`              |
| Constants        | `UPPER_SNAKE` | `RAW_DATA_DIR`             |
| Notebooks        | `NN_desc`     | `01_eda.ipynb`             |
| Result figures   | descriptive   | `pca_player_clusters.png`  |
