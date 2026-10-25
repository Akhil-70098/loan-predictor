# LoanLens — Loan Approval Predictor

A fourth-year academic project: a Django website that accepts an applicant’s profile and uses machine learning to predict loan approval. It uses the **static CSV datasets included in this repository**, not live bank or credit-bureau data.

The updated app has a responsive dashboard inspired by the supplied layout reference: a slim icon sidebar, top navigation, blue accents, plain-language guidance cards, and a loan-profile form with a preparation guide. Technical evaluation metrics remain in the training report; the user interface uses plain language. The app also includes server-side validation, reproducible model training, and local SQLite storage for submissions and predictions.

## Quick start

Use Python 3.13, the version verified with the pinned dependencies. Open a terminal in this project folder:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python train_models.py
python manage.py migrate
python manage.py runserver
```

Open **http://127.0.0.1:8000/**. Enter your profile and select **Get my prediction**. Stop the server with **Ctrl+C**.

On Windows, replace the activation command with `.venv\Scripts\activate` and use `python` instead of `python3` when creating the environment.

For subsequent runs:

```sh
source .venv/bin/activate
python manage.py runserver
```

If port 8000 is busy, use `python manage.py runserver 8001` and open http://127.0.0.1:8001/. Results use named Django routes, so they also work on other ports.

## What the app does

1. Validates personal, household, income, loan, and credit-history inputs.
2. Predicts approval with a Random Forest classifier and produces an experimental interest output with a separate Random Forest regressor.
3. Saves the submitted values, prediction, interest output, timestamp, and model version into the existing `db.sqlite3` database.
4. Shows the saved result and a history of applications belonging to the current browser. Refreshing the result does not create another submission. Submitting the form again creates a new record.

Email, phone, and co-applicant name are optional. Contact details are stored but **never sent to either model**. There are no external APIs, fonts, analytics, or UI libraries needed by the new pages.

## Screenshots: how it works

The screenshots below show the running application with fictional demo data.

### 1. Explore the dashboard

Open the home page to see an introduction to loan estimates and a simple explanation of the three-step process. Select **New application** or **Apply** in the sidebar to jump to the form.

![LoanLens dashboard showing plain-language guidance and the new application entry point](docs/dashboard-desktop.jpg)

### 2. Enter a loan profile

Complete the personal, household, and financial sections, then select **Get my prediction**. Email, phone, and co-applicant name are optional. Enter loan amounts in thousands: `120` represents 120,000 currency units. A term of `360` represents 360 months under the app’s dataset assumptions.

![Loan application form with personal details, household inputs, financial inputs, and the prediction button](docs/form-desktop.jpg)

### 3. Review the saved prediction

The result page shows the predicted outcome, requested loan amount, term, and combined income. It explains that a lender must provide an interest-rate quote. The submitted profile and result are saved in SQLite. The example below uses the fictional name **Layout Demo**, income of `5849`, a loan amount of `120`, and a term of `360` months.

Select **Try another profile** to run another prediction, or **My result** in the sidebar to revisit the latest saved result in the same browser session. The output is an academic estimate, not a lending decision or bank offer.

![Saved prediction for the fictional Layout Demo profile, showing approval predicted and a summary of the loan inputs](docs/result-desktop.jpg)

### 4. Reopen a saved application

Select **Saved** in the sidebar, then **View** beside an application to reopen all its submitted details and original estimate. Records remain in SQLite after the server restarts. History shows only applications belonging to the current browser, with ten records per page.

![Saved application history showing an approval and a non-approval example](docs/history-desktop.jpg)

### 5. Use it on mobile

The dashboard cards and form stack vertically on narrow screens. The same prediction flow is available on mobile.

<details>
<summary>View mobile screenshots</summary>

<p><strong>Dashboard and application form</strong></p>
<img src="docs/form-mobile.jpg" alt="Mobile dashboard and loan application form arranged in a single column" width="320">

<p><strong>Saved prediction</strong></p>
<img src="docs/result-mobile.jpg" alt="Mobile result page showing a saved loan prediction and its input summary" width="320">

</details>

## Dataset and model details

- `modified.csv`: 981 preprocessed rows, 16 input features. Only the 614 rows marked `source=train` are used for classifier training and validation. The other 367 rows already have labels, but their provenance is unknown, so they are excluded.
- Loan evaluation: fixed seed 42, stratified 80/20 split of the eligible rows. The report includes accuracy, balanced accuracy, a majority-class baseline, and the confusion matrix (`[[TN, FP], [FN, TP]]`). After evaluation, the delivered classifier is fitted on all 614 eligible rows.
- `interest.csv`: 981 rows. The original `source` split is retained: 499 training rows and 482 evaluation rows. The report includes MAE, R², and a mean-prediction baseline. This model is fitted only on its training partition.
- `artifacts/models.pickle`: locally generated models and model identifier. Only load trusted local pickle files. Use the pinned dependency versions and retrain if the Python/scikit-learn environment changes.
- `artifacts/training_report.json`: evaluation results, dataset hashes, package version, training time, seed, and limitations. The identifier describes the dataset and fixed model recipe/environment, rather than an individual submission.

Retrain both models with `python train_models.py`, then restart the server to clear its model cache. The legacy `TrainModelUtil.py` and `TrainModelUtil2.py` now invoke this shared training workflow. The original root-level `mlModel.pickle` and `interest.pickle` are preserved for reference and are no longer loaded.

### Input contract and limitations

Income is entered in the dataset’s currency units; loan amounts are entered in **thousands** (for example, `120` represents 120,000 units). Loan term is treated as **months** (`360` = 30 years). The original data’s currency and units are not documented: these are conventional interpretations, not verified facts.

Education uses `0 = graduate`, `1 = not graduate`, matching the conventional dataset encoding. Gender uses `1 = male`, `0 = female`; married and self-employed use `1 = yes`. Dependents and property area are encoded with the same one-hot feature order at training and inference. Credit history is a binary dataset indicator, not proof that someone has no outstanding loans.

Most interest targets are `0.5`; the rate period and units are undocumented. The result page therefore shows **Interest rate unavailable**, rather than exposing an ambiguous number as a quote. The experimental output is retained in the database for academic inspection. There is no arbitrary interest cap or fabricated rejection explanation.

This is an educational demo, not a lending decision system. Dataset provenance and upstream preprocessing are unavailable, so leakage before the supplied CSVs cannot be ruled out. Demographic features may introduce unfairness. Metrics on this small static dataset do not establish real-world lending accuracy, and extreme inputs may be outside the training distribution. No causal or individual rejection explanation is provided.

**Stored predictions are not ground truth.** New submissions are not automatically added to training. Retraining on them would require verified outcomes, appropriate consent, and a separate evaluation process.

## Verified results

The completed upgrade was checked with all 15 Django tests passing, clean Django system and migration checks, and real browser submissions for approval and non-approval. Fictional browser test records are retained in SQLite as `Browser Demo`, `Browser Demo — second profile`, and `Layout Demo`, and `Saved Demo`. The redesigned desktop (1440 px) and mobile (390 px) layouts were inspected; the mobile form had no horizontal overflow.

The loan holdout scored **82.11% accuracy**, **71.78% balanced accuracy**, versus **69.11% majority-baseline accuracy**, over 123 rows. Interest MAE was **0.00237** in the undocumented target units (mean-baseline MAE: **0.07263**). These numbers describe the supplied dataset, not lending performance in practice. Full details are in `artifacts/training_report.json`.

## SQLite and administration

The app registers a new `loanapprover_loanapplication` table through a Django migration; existing authentication and session tables are retained. During this upgrade, the original database was backed up to `backups/db.before-upgrade.sqlite3`. Back up your database before future changes.

To inspect saved applications in Django admin:

```sh
python manage.py createsuperuser
python manage.py runserver
```

Visit http://127.0.0.1:8000/admin/ and open **Loan applications**. Admin access requires login; there is no public submission list. The browser can see its latest result through `/result/`, all its saved applications through `/applications/`, and individual records through `/applications/<id>/`. These views use a private browser identifier held in the Django session. Browser access lasts up to one year while its cookies are retained. Clearing cookies or changing browsers removes browser access, but does not delete the database records. Admin users can retrieve all records. Existing records without a browser identifier remain available to administrators; the latest legacy record is adopted only when its original session is present. Admin users can delete sample submissions.

Use fictional personal details for demos. The local database contains contact and financial inputs; do not publish it. The original database and user accounts are preserved locally and excluded from Git. A fresh clone creates an empty SQLite database when you run `python manage.py migrate`; create your own admin account with `python manage.py createsuperuser`.

## Checks

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

The 15 tests cover real approval and non-approval examples, valid co-applicant-only income, invalid inputs, saved history and pagination, older-record retrieval, returning-browser access, separation between browsers, legacy-record access, non-duplicating result refresh, CSRF enforcement, missing-model handling, and training/inference feature order. See [tested scenarios](docs/testing.md) for details.

## Project structure

```text
loanpredictor/          Django settings and routes
loanapprover/          Forms, inference, database model, views, admin, tests
loanapprover/migrations/  Database schema changes
templates/             Shared layout, form, and result page
static/css/app.css     Responsive interface, with no external assets
train_models.py        Reproducible training and evaluation
artifacts/             Retrained model bundle and evaluation report
modified.csv           Static loan dataset
interest.csv           Static interest dataset
db.sqlite3             Local database
requirements.txt       Tested dependency versions
```

## Troubleshooting and deployment

- **“Estimates are temporarily unavailable”**: run `python train_models.py` from the activated environment, then restart the server.
- **“No such table: loanapprover_loanapplication”**: run `python manage.py migrate`.
- **Missing Python package**: activate `.venv`, then run `python -m pip install -r requirements.txt`.
- **Opening `/result/` sends you to the form**: this browser session has no saved application yet; submit the form first.

`runserver` and the default settings are for local development. Deployment needs an environment-provided `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, a comma-separated `DJANGO_ALLOWED_HOSTS`, HTTPS, secure cookies, static-file hosting (`python manage.py collectstatic`), and a production application server. Do not expose this academic demo as a real lending service.
