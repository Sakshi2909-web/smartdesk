# SmartDesk
Practice IT help desk app. All data is fictional.

## Features
- Sorts tickets into categories with P1-P3 priority using keyword rules
- 30-minute first-response due time with overdue highlight
- Identity check before account-related tickets can be resolved
- Escalation, troubleshooting notes and recurring-issue report

## Run
    pip install -r requirements.txt
    uvicorn app:app --reload
Open http://127.0.0.1:8000. Run tests with `pytest`.

Demo users: E101 (answer: greenwood), E102 (answer: lotus).

## Limits
Demo only: no agent login, and security questions are not a production-grade identity check.
