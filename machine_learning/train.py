"""Train candidates on train only, tune threshold on validation, report held-out test.
Run from project root: python -m machine_learning.train
Models export JSON for transparent, dependency-light server-side serving.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    roc_auc_score, average_precision_score, accuracy_score, precision_score,
    recall_score, f1_score, confusion_matrix, classification_report,
)
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB
from machine_learning.data import generate_transactions, FEATURE_NAMES, MERCHANT_CORPUS

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"

def metric_set(y, probability, threshold):
    pred = (probability >= threshold).astype(int)
    return {
        "roc_auc": round(float(roc_auc_score(y, probability)), 4),
        "pr_auc": round(float(average_precision_score(y, probability)), 4),
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
    }

def train_fraud():
    X, y = generate_transactions()
    train_x, hold_x, train_y, hold_y = train_test_split(X, y, test_size=.4, stratify=y, random_state=42)
    val_x, test_x, val_y, test_y = train_test_split(hold_x, hold_y, test_size=.5, stratify=hold_y, random_state=42)
    models = {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=42)),
        "Random forest": RandomForestClassifier(n_estimators=100, max_depth=10, min_samples_leaf=8, random_state=42, n_jobs=2),
        "Gradient boosting": HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=15, l2_regularization=1, random_state=42),
    }
    comparison = []
    deployed = None
    for name, model in models.items():
        model.fit(train_x, train_y)
        val_prob = model.predict_proba(val_x)[:,1]
        # Select one threshold using validation only; test never tunes either model or threshold.
        thresholds = np.arange(10, 86, 5)/100
        threshold = float(max(thresholds, key=lambda t: f1_score(val_y, val_prob>=t, zero_division=0)))
        result = {"name": name, "threshold": threshold, "validation": metric_set(val_y, val_prob, threshold),
                  "test": metric_set(test_y, model.predict_proba(test_x)[:,1], threshold)}
        comparison.append(result)
        if name == "Logistic regression":
            scaler, clf = model.steps[0][1], model.steps[1][1]
            coef = clf.coef_[0]/scaler.scale_
            bias = float(clf.intercept_[0]-np.dot(coef, scaler.mean_))
            exported = 1/(1+np.exp(-(test_x@coef+bias)))
            assert np.max(np.abs(exported-model.predict_proba(test_x)[:,1])) < 1e-10
            deployed = {"name":name, "version":"cedra-fraud-v1", "features":list(FEATURE_NAMES),
                        "coef":coef.tolist(), "intercept":bias,"threshold":threshold,
                        "training_samples":len(train_y), "test_samples":len(test_y),
                        "auc":result["test"]["roc_auc"],"metrics":result["test"],
                        "comparison":comparison, "validation_samples":len(val_y),
                        "synthetic_prevalence":round(float(y.mean()),4),
                        "selection_reason":"Logistic regression deployed for exact additive log-odds explanations and small serving footprint. Comparisons are held-out synthetic results only."}
    assert deployed is not None
    (ARTIFACTS/"fraud_model.json").write_text(json.dumps(deployed,indent=2),encoding="utf-8")
    print(json.dumps({"models":comparison,"deployed":deployed["name"]},indent=2))

def train_categories():
    # Hold out entire descriptions, not near-duplicate augmented rows.
    train_docs, train_labels, test_docs, test_labels = [], [], [], []
    for label, descriptions in MERCHANT_CORPUS.items():
        for doc in descriptions[:-2]:
            train_docs.append(doc); train_labels.append(label)
        for doc in descriptions[-2:]:
            test_docs.append(doc); test_labels.append(label)
    vectorizer = CountVectorizer().fit(train_docs)
    classifier = MultinomialNB(alpha=.5).fit(vectorizer.transform(train_docs),train_labels)
    pred = classifier.predict(vectorizer.transform(test_docs))
    metrics = classification_report(test_labels,pred,zero_division=0,output_dict=True)
    # Refit on all curated examples after held-out evaluation for serving.
    all_docs=train_docs+test_docs; all_labels=train_labels+test_labels
    v=CountVectorizer().fit(all_docs); c=MultinomialNB(alpha=.5).fit(v.transform(all_docs),all_labels)
    artifact = {"name":"Multinomial Naive Bayes","vocabulary":v.vocabulary_,
               "classes":c.classes_.tolist(),"log_prior":c.class_log_prior_.tolist(),
               "log_prob":c.feature_log_prob_.tolist(),"training_samples":len(all_docs),
               "evaluation":{"test_samples":len(test_docs),"macro_f1":round(metrics["macro avg"]["f1-score"],4),
                             "accuracy":round(metrics["accuracy"],4)}}
    (ARTIFACTS/"category_model.json").write_text(json.dumps(artifact),encoding="utf-8")
    print("Merchant classifier held-out metrics:",artifact["evaluation"])

if __name__=="__main__":
    ARTIFACTS.mkdir(exist_ok=True)
    train_fraud()
    train_categories()
