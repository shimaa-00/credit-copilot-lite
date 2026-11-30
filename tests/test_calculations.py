"""Unit tests for the loan arithmetic.

Expected values come from the five application packs in corpus/applications
and the policy text (CP-4.2, CP-4.3); they were checked by hand before the
code was written.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pytest

from copilot_domain.calculations import (
    add_months,
    age_at_maturity,
    age_on,
    completed_months_between,
    debt_burden_ratio,
    max_eligible_amount,
    monthly_installment,
)
from copilot_domain.errors import InvalidApplication

D = Decimal


def as_percent(ratio: Decimal) -> Decimal:
    return (ratio * 100).quantize(D("0.01"), rounding=ROUND_HALF_UP)


# app, amount, months, annual rate, net income, obligations, instalment, DBR %
APPLICATIONS = [
    ("APP-001", "300000", 60, "0.24", "30000", "4000", "8630.39", "42.10"),
    ("APP-002", "350000", 60, "0.24", "30000", "4000", "10068.79", "46.90"),
    ("APP-003", "250000", 60, "0.24", "22000", "2000", "7191.99", "41.78"),
    ("APP-004", "200000", 48, "0.24", "18000", "1500", "6520.37", "44.56"),
    ("APP-005", "100000", 36, "0.22", "16000", "2500", "3819.05", "39.49"),
]


# --- Instalment ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("app", "amount", "months", "rate", "income", "obligations", "installment", "dbr"),
    APPLICATIONS,
)
def test_installment_and_dbr_for_each_application(
    app, amount, months, rate, income, obligations, installment, dbr
):
    result = monthly_installment(D(amount), D(rate), months)

    assert result == D(installment)
    assert as_percent(debt_burden_ratio(D(obligations), result, D(income))) == D(dbr)


def test_installment_is_rounded_to_cents():
    result = monthly_installment(D("300000"), D("0.24"), 60)

    assert result.as_tuple().exponent == -2


def test_installment_rounds_half_up():
    # One month at 12% means instalment = P x 1.01, so these land exactly on
    # half a cent. Half up gives .51 / .53; banker's rounding would give .50 / .52.
    assert monthly_installment(D("100.50"), D("0.12"), 1) == D("101.51")
    assert monthly_installment(D("2.50"), D("0.12"), 1) == D("2.53")


def test_dbr_is_not_rounded():
    # APP-002: 14,068.79 / 30,000 = 0.468959666...; must not become 0.47.
    ratio = debt_burden_ratio(D("4000"), D("10068.79"), D("30000"))

    assert D("0.4689") < ratio < D("0.4690")


# --- Maximum eligible amount ----------------------------------------------------


def test_max_eligible_amount_app_001_under_cp_2025():
    assert max_eligible_amount(D("30000"), D("4000"), D("0.45"), D("0.24"), 60) == D("330000")


def test_max_eligible_amount_app_001_at_50_percent_matches_brief_example():
    # The brief's worked example (E.2) shows 382,000: that is the 50% CP-2024 limit.
    assert max_eligible_amount(D("30000"), D("4000"), D("0.50"), D("0.24"), 60) == D("382000")


@pytest.mark.parametrize(
    ("app", "amount", "months", "rate", "income", "obligations", "installment", "dbr"),
    APPLICATIONS,
)
def test_max_eligible_amount_is_the_largest_that_fits(
    app, amount, months, rate, income, obligations, installment, dbr
):
    max_dbr = D("0.45")
    result = max_eligible_amount(D(income), D(obligations), max_dbr, D(rate), months)

    def fits(principal):
        new_installment = monthly_installment(principal, D(rate), months)
        return debt_burden_ratio(D(obligations), new_installment, D(income)) <= max_dbr

    assert result % 1000 == 0
    assert fits(result)
    assert not fits(result + 1000)


def test_max_eligible_amount_is_zero_when_obligations_use_the_whole_allowance():
    assert max_eligible_amount(D("10000"), D("4500"), D("0.45"), D("0.24"), 60) == D("0")
    assert max_eligible_amount(D("10000"), D("6000"), D("0.45"), D("0.24"), 60) == D("0")


# --- Age at maturity ------------------------------------------------------------


def test_age_at_maturity_app_003_is_61():
    # Born 20 Jun 1968, applied 10 Apr 2025, 60 months -> last instalment 10 Apr 2030.
    assert age_at_maturity(date(1968, 6, 20), date(2025, 4, 10), 60) == 61


def test_age_at_maturity_app_001():
    assert age_at_maturity(date(1987, 4, 12), date(2025, 4, 3), 60) == 42


def test_age_counts_the_birthday_on_the_day_itself():
    assert age_on(date(1990, 5, 10), date(2050, 5, 9)) == 59
    assert age_on(date(1990, 5, 10), date(2050, 5, 10)) == 60


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2025, 4, 10), 60, date(2030, 4, 10)),
        (date(2025, 11, 15), 2, date(2026, 1, 15)),
        (date(2024, 1, 31), 1, date(2024, 2, 29)),  # leap year
        (date(2025, 1, 31), 1, date(2025, 2, 28)),
        (date(2025, 12, 31), 12, date(2026, 12, 31)),
    ],
)
def test_add_months(start, months, expected):
    assert add_months(start, months) == expected


# --- Completed months (employment duration, CP-3.2) ------------------------------


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (date(2019, 9, 1), date(2025, 4, 3), 67),  # APP-001
        (date(2025, 4, 3), date(2025, 4, 3), 0),  # same day
        (date(2024, 10, 3), date(2025, 4, 3), 6),  # exactly six months
        (date(2024, 10, 4), date(2025, 4, 3), 5),  # one day short
        (date(2025, 1, 15), date(2025, 3, 10), 1),
        # Month ends: the last day of a short month completes the month.
        (date(2025, 1, 31), date(2025, 2, 28), 1),
        (date(2025, 1, 31), date(2025, 2, 27), 0),
        (date(2024, 1, 31), date(2024, 2, 29), 1),  # leap year
        (date(2024, 1, 31), date(2024, 2, 28), 0),
        (date(2024, 8, 31), date(2025, 2, 28), 6),
        (date(2024, 2, 29), date(2025, 2, 28), 12),  # leap day to one year later
    ],
)
def test_completed_months_between(start, end, expected):
    assert completed_months_between(start, end) == expected


def test_completed_months_rejects_start_after_end():
    with pytest.raises(InvalidApplication):
        completed_months_between(date(2025, 4, 4), date(2025, 4, 3))


@pytest.mark.parametrize("start", [date(2020, 1, 31), date(2019, 5, 17), date(2024, 2, 29)])
def test_completed_months_agrees_with_add_months(start):
    for k in range(0, 80):
        assert completed_months_between(start, add_months(start, k)) == k


# --- Invalid input --------------------------------------------------------------


@pytest.mark.parametrize(
    ("principal", "rate", "months"),
    [
        (300000.0, D("0.24"), 60),  # float amount
        (300000, D("0.24"), 60),  # int amount: convert explicitly
        (D("300000"), 0.24, 60),  # float rate
        (D("0"), D("0.24"), 60),
        (D("-1000"), D("0.24"), 60),
        (D("300000"), D("0"), 60),
        (D("300000"), D("0.24"), 0),
        (D("300000"), D("0.24"), 60.0),
        (D("300000"), D("0.24"), True),
        (D("NaN"), D("0.24"), 60),
        (D("Infinity"), D("0.24"), 60),
    ],
)
def test_installment_rejects_invalid_input(principal, rate, months):
    with pytest.raises(InvalidApplication):
        monthly_installment(principal, rate, months)


def test_dbr_rejects_zero_income():
    with pytest.raises(InvalidApplication):
        debt_burden_ratio(D("1000"), D("500"), D("0"))


def test_dbr_rejects_negative_obligations():
    with pytest.raises(InvalidApplication):
        debt_burden_ratio(D("-1"), D("500"), D("10000"))


def test_age_at_maturity_rejects_birth_after_application():
    with pytest.raises(InvalidApplication):
        age_at_maturity(date(2026, 1, 1), date(2025, 4, 10), 60)
