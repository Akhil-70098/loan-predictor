"""Shared feature contract for training and inference."""
from functools import lru_cache
from pathlib import Path
import pickle
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
FEATURES = ['Gender', 'married', 'Education', 'selfemployment', 'applicantincome',
            'coapplicantincome', 'loanamount', 'Loan_amount_term', 'Credit_history',
            'dependents_0', 'dependents_1', 'dependents_2', 'dependents_3',
            'Property_area_0', 'Property_area_1', 'Property_area_2']
INTEREST_FEATURES = ['loanamount', 'applicant_income']

@lru_cache(maxsize=1)
def load_bundle():
    # Only load artifacts generated locally by train_models.py.
    with (ROOT / 'artifacts/models.pickle').open('rb') as handle:
        return pickle.load(handle)

def predict(data):
    bundle = load_bundle()
    values = [data[k] for k in ('gender', 'marital', 'education', 'selfemployment',
                              'income', 'co_income', 'loan_amount', 'loan_term', 'credit_history')]
    values += [int(data['dependents'] == x) for x in ('0', '1', '2', '3+')]
    values += [int(data['property_area'] == x) for x in ('rural', 'semi urban', 'urban')]
    frame = pd.DataFrame([values], columns=FEATURES)
    approved = bool(bundle['loan'].predict(frame)[0])
    interest = float(bundle['interest'].predict(pd.DataFrame(
        [[data['loan_amount'], data['income']]], columns=INTEREST_FEATURES))[0])
    return approved, round(interest, 3), bundle['version']
