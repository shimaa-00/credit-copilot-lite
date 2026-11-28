from datetime import date
from decimal import Decimal

import pytest

from copilot_domain.errors import PolicyEditionNotFound, PricingNotFound
from copilot_domain.policy_selector import select_annual_rate, select_policy_edition


@pytest.mark.parametrize(
    ("application_date", "expected"),
    [
        (date(2024, 1, 1), "CP-2024"),
        (date(2025, 2, 28), "CP-2024"),
        (date(2025, 3, 1), "CP-2025"),  # first day of the new edition
        (date(2025, 3, 15), "CP-2025"),
        (date(2026, 1, 1), "CP-2025"),
    ],
)
def test_edition_in_force_on_the_application_date(application_date, expected):
    assert select_policy_edition(application_date).code == expected


def test_no_edition_before_2024():
    with pytest.raises(PolicyEditionNotFound):
        select_policy_edition(date(2023, 12, 31))


@pytest.mark.parametrize(
    ("tenor", "salary_transferred", "rate"),
    [
        (12, False, "0.22"),
        (36, False, "0.22"),
        (37, False, "0.24"),  # band edge
        (60, False, "0.24"),
        (61, False, "0.26"),
        (48, True, "0.22"),
        (36, True, "0.20"),
    ],
)
def test_rate_by_tenor_band(tenor, salary_transferred, rate):
    assert select_annual_rate(tenor, salary_transferred).annual_rate == Decimal(rate)


@pytest.mark.parametrize("tenor", [11, 73])
def test_no_rate_outside_the_table(tenor):
    with pytest.raises(PricingNotFound):
        select_annual_rate(tenor, salary_transferred=False)
