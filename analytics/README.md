# /analytics (50 marks)

Zepto's analyst-to-data-scientist workflow in one pass: profile the Titanic
dataset, clean it defensibly, tell a visual data story, then build and
rigorously evaluate a full predictive-modeling pipeline on the same data.

## One cohesive pipeline, not two exercises
The raw dataset is loaded **exactly once**, in `01_eda.ipynb`, via
`sns.load_dataset('titanic')` (requires internet the first time; cached
locally afterward). Immediately after loading, it's saved as the committed
offline fallback `titanic.csv`, so grading works via `pd.read_csv` even
without network access. `02_modeling.ipynb` reads that same committed CSV
and continues straight into the modeling pipeline — it never reloads the
raw dataset independently.

- **`01_eda.ipynb`** — Part A: profiling, percentage-threshold missing-value
  handling, univariate/bivariate/multivariate analysis, correlation, and an
  exploratory z-score sanity check.
- **`02_modeling.ipynb`** — Part B: stratified split → `ColumnTransformer`
  preprocessing (fit-on-train-only) → three classifiers → full evaluation →
  imbalance-handling comparison → `GridSearchCV` hyperparameter tuning with
  OOB score → a linear-regression side-task predicting `fare` → a final
  model-comparison table and recommendation → a saved, reloadable
  end-to-end pipeline.

## Key design decisions

**Missing-value strategy (percentage-threshold rule):**
- `embarked`/`embark_town` (0.22% missing, <5%) → drop the 2 affected rows.
- `age` (19.87% missing, 5–30%) → median impute (robust to outliers).
- `deck` (77.22% missing, too high to impute reliably) → **drop the column
  entirely** rather than encode "missing" as its own category, since at
  that rate any encoded value would be mostly fabricated, and `deck`'s
  signal is largely redundant with `pclass`/`fare`.

**Correlation matrix:** restricted to exactly the six specified columns
(`survived`, `pclass`, `age`, `sibsp`, `parch`, `fare`), excluding the
derived/redundant boolean flags `adult_male` and `alone`. The two strongest
off-diagonal correlations are `fare`↔`pclass` (r = -0.548) and
`sibsp`↔`parch` (r = +0.415).

**Modeling features:** `pclass`, `sex`, `age`, `sibsp`, `parch`, `fare`,
`embarked` → target `survived`. Preprocessing (median/most-frequent
imputation, one-hot encoding for `sex`/`embarked`, standard scaling for
numerics) is wrapped in a `ColumnTransformer` inside a `Pipeline`, fit only
on the training split.

**Three classifiers evaluated:** Logistic Regression (highest ROC-AUC,
0.843), Decision Tree (weakest overall), Random Forest (best recall/F1
among the base three). The imbalance-handling comparison on Random Forest
found SMOTE (applied to the training fold only, via an `imblearn` Pipeline)
gave the best recall/F1 trade-off, so **Random Forest + SMOTE is the
recommended deployment choice** — full reasoning is in the notebook.

**Hyperparameter tuning:** `GridSearchCV` over `n_estimators`, `max_depth`,
`max_features` on a `RandomForestClassifier(oob_score=True, bootstrap=True)`;
best params `max_depth=8, max_features='log2', n_estimators=100`, OOB score
0.820.

**Regression side-task:** predicting `fare` with linear regression yields
R² = 0.398 (Adj. R² = 0.373) — modest, as expected given `fare`'s strong
right skew (established in the EDA notebook) — and the residual plot shows
visible heteroscedasticity (spread widening as predicted fare increases).

**Saved artifact:** the complete fitted pipeline (preprocessing + SMOTE +
Random Forest) is saved with `joblib.dump` as `best_pipeline.joblib`, and
`02_modeling.ipynb`'s final cells reload it with `joblib.load` and confirm
it predicts correctly end-to-end on a single row of raw, unprocessed new
passenger data.

## How to run
```bash
cd analytics
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace 01_eda.ipynb
jupyter nbconvert --to notebook --execute --inplace 02_modeling.ipynb
# or open both in Jupyter and run all cells interactively, in that order
```
Generated chart images are saved to `plots/`. The committed `titanic.csv` and
`best_pipeline.joblib` are produced by (and already present from) the runs
above.

## Fallback / free-path note
`sns.load_dataset('titanic')` needs internet only on its very first call
(it fetches from Seaborn's public data repo and caches locally); the
committed `titanic.csv` is a zero-network fallback for grading. No paid
service is used anywhere in this module.
