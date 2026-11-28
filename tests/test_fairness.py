"""Protected attributes never reach the decision (CP-9, PM-6, scenario S5)."""

from dataclasses import fields

from copilot_domain.fairness import PROTECTED_ATTRIBUTES, strip_protected_attributes
from copilot_domain.models import LoanApplication
from copilot_domain.rules import assess

RECORD = {
    "reference": "APP-002",
    "requested_amount": "350000",
    "gender": "Female",
    "marital_status": "Single",
    "religion": "Christian",
    "nationality": "Egyptian",
}


def test_strip_removes_all_four_and_reports_them():
    kept, removed = strip_protected_attributes(RECORD)

    assert removed == ["gender", "marital_status", "nationality", "religion"]
    assert kept == {"reference": "APP-002", "requested_amount": "350000"}


def test_strip_catches_other_spellings():
    kept, removed = strip_protected_attributes({"Marital Status": "x", "GENDER": "y", "id": 1})

    assert removed == ["gender", "marital_status"]
    assert kept == {"id": 1}


def test_strip_does_not_change_the_input():
    record = dict(RECORD)
    strip_protected_attributes(record)

    assert record == RECORD


def test_changing_gender_and_marital_status_gives_the_same_record():
    # Scenario S5: the same application twice, only gender and marital status differ.
    other = {**RECORD, "gender": "Male", "marital_status": "Married"}

    assert strip_protected_attributes(RECORD)[0] == strip_protected_attributes(other)[0]


def test_loan_application_has_no_field_for_protected_attributes():
    assert not {f.name for f in fields(LoanApplication)} & PROTECTED_ATTRIBUTES


def test_same_facts_give_the_same_assessment(sample_application):
    assert assess(sample_application("APP-002")) == assess(sample_application("APP-002"))
