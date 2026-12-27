---
name: scikit-learn-ml-skill
description: "Full scikit-learn pipelines: feature engineering, cross-validation, model selection, evaluation metrics, and production export. Use for: sklearn pipeline, feature engineering, ML model, classification, regression."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Python data science environments
metadata:
  grok:
    tags: [sklearn, ml, pipelines, feature-engineering]
    related_skills: [pytorch-nn-skill, ai-eval-monitoring-skill]
---

# scikit-learn ML Skill

## When to Use
- Classical ML tasks, tabular data, baselines before deep learning
- Building reproducible pipelines that can be exported

## Core Workflow
1. Train/test split or cross-validation first
2. Pipeline with ColumnTransformer + preprocessing
3. Model selection with GridSearchCV / RandomizedSearchCV
4. Evaluate with proper metrics (not only accuracy)
5. Persist with joblib

## Pipeline Skeleton
```python
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
pipe = Pipeline([
    ("prep", ColumnTransformer(...)),
    ("model", SomeEstimator())
])
```

## Evaluation
- Classification: precision/recall/F1, ROC-AUC, PR curve
- Regression: MAE, RMSE, R²
- Always report on held-out data

## Gotchas
- Data leakage is the #1 silent killer — fit transformers only on train
- Prefer Pipeline over manual steps
