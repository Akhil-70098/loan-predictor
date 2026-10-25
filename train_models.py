"""Reproducible local training; no submissions are used as ground-truth labels."""
import hashlib
import json
import pickle
from datetime import datetime, timezone
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from loanapprover.ml import ROOT, FEATURES, INTEREST_FEATURES


def train():
    loans = pd.read_csv(ROOT / 'modified.csv')
    labeled = loans.loc[loans.source == 'train'].copy()
    xtrain, xtest, ytrain, ytest = train_test_split(
        labeled[FEATURES], labeled.loan_status, test_size=0.2, stratify=labeled.loan_status, random_state=42)
    classifier = RandomForestClassifier(n_estimators=300, min_samples_leaf=4, random_state=42, n_jobs=1)
    classifier.fit(xtrain, ytrain)
    predictions = classifier.predict(xtest)
    baseline = DummyClassifier(strategy='most_frequent').fit(xtrain, ytrain)
    interest = pd.read_csv(ROOT / 'interest.csv')
    itr = interest.loc[interest.source == 'train']
    ite = interest.loc[interest.source == 'test']
    regressor = RandomForestRegressor(n_estimators=200, min_samples_leaf=2, random_state=42, n_jobs=1)
    regressor.fit(itr[INTEREST_FEATURES], itr.Interest_rate)
    ipred = regressor.predict(ite[INTEREST_FEATURES])
    ibase = DummyRegressor(strategy='mean').fit(itr[INTEREST_FEATURES], itr.Interest_rate)
    hashes = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in ('modified.csv', 'interest.csv')}
    version = hashlib.sha256((str(hashes) + sklearn.__version__ + 'rf-v1').encode()).hexdigest()[:12]
    report = {
        'model_version': version, 'trained_at': datetime.now(timezone.utc).isoformat(),
        'sklearn_version': sklearn.__version__, 'seed': 42, 'data_sha256': hashes,
        'loan': {'eligible_rows': len(labeled), 'excluded_test_rows': len(loans)-len(labeled),
                 'training_rows': len(xtrain), 'holdout_rows': len(xtest),
                 'accuracy': accuracy_score(ytest, predictions),
                 'balanced_accuracy': balanced_accuracy_score(ytest, predictions),
                 'baseline_accuracy': accuracy_score(ytest, baseline.predict(xtest)),
                 'confusion_matrix_labels_0_1': confusion_matrix(ytest, predictions, labels=[0, 1]).tolist()},
        'interest': {'training_rows': len(itr), 'holdout_rows': len(ite),
                     'mae': mean_absolute_error(ite.Interest_rate, ipred),
                     'r2': r2_score(ite.Interest_rate, ipred),
                     'baseline_mae': mean_absolute_error(ite.Interest_rate, ibase.predict(ite[INTEREST_FEATURES]))},
        'limitations': ['Static preprocessed data; source and preprocessing provenance unavailable.',
                       'Loan CSV test labels excluded because their provenance is unknown.',
                       'Education assumed 0=graduate, 1=not graduate based on conventional dataset encoding.',
                       'Term interpreted as months and loan amount as thousands; original units unverified.',
                       'Interest values mostly 0.5; rate period and units are undocumented. Not an APR quote.',
                       'Metrics evaluate supplied preprocessed data; upstream preprocessing leakage cannot be ruled out.',
                       'Demographic inputs may encode bias; academic demonstration only.']}
    # Evaluate first, then refit the classifier on all eligible labeled records.
    classifier.fit(labeled[FEATURES], labeled.loan_status)
    (ROOT / 'artifacts').mkdir(exist_ok=True)
    with (ROOT / 'artifacts/models.pickle').open('wb') as handle:
        pickle.dump({'loan': classifier, 'interest': regressor, 'version': version}, handle)
    (ROOT / 'artifacts/training_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    train()
