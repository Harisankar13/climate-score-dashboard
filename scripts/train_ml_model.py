from pathlib import Path
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, roc_auc_score

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.impute import SimpleImputer


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = PROJECT_ROOT / "data" / "processed" / "final_dataset.csv"
OUT_DIR = PROJECT_ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)


def main():
    df = pd.read_csv(DATA_FILE)

    # Target
    y = df["sbti_present"].astype(int)

    # Features
    features_numeric = ["market_cap", "revenue_latest", "capex_latest", "capex_intensity"]
    features_categorical = ["sector"]

    X = df[features_numeric + features_categorical].copy()

    # Train-test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    # Preprocessing:
    # - Numeric: median imputation
    # - Categorical: most_frequent imputation + one-hot
    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
    ])

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, features_numeric),
            ("cat", categorical_transformer, features_categorical),
        ]
    )

    models = {
        "LogisticRegression": LogisticRegression(max_iter=2000),
        "RandomForest": RandomForestClassifier(
            n_estimators=400, random_state=42, class_weight="balanced"
        ),
    }

    results = []

    for name, model in models.items():
        pipe = Pipeline([
            ("prep", preprocessor),
            ("model", model),
        ])

        pipe.fit(X_train, y_train)

        y_pred = pipe.predict(X_test)
        y_prob = pipe.predict_proba(X_test)[:, 1]

        auc = roc_auc_score(y_test, y_prob)

        print("\n" + "=" * 60)
        print(f"MODEL: {name}")
        print("ROC AUC:", round(auc, 3))
        print(classification_report(y_test, y_pred))

        results.append({"model": name, "roc_auc": auc})

    results_df = pd.DataFrame(results).sort_values("roc_auc", ascending=False)
    out_path = OUT_DIR / "ml_model_results.csv"
    results_df.to_csv(out_path, index=False)

    print(f"\nSaved ML results to: {out_path}")


if __name__ == "__main__":
    main()
