"""Loan arithmetic from the Consumer Credit Policy (CP-2, CP-4).

Every amount is a `Decimal`, never a float: floats cannot represent most
decimal fractions exactly (0.1 + 0.2 != 0.3), which is unacceptable for money.
Rates are fractions, so 24% is passed as Decimal("0.24").
"""

import calendar
from datetime import date
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from copilot_domain.errors import InvalidApplication

CENT = Decimal("0.01")
MONTHS_PER_YEAR = 12
ELIGIBLE_AMOUNT_STEP = Decimal("1000")


def monthly_installment(principal: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    """Equal monthly instalment on a reducing balance (CP-4.2, PS-5).

    instalment = P x r / (1 - (1 + r)^-n), r = annual rate / 12,
    rounded to two decimal places, half up.
    """
    _require_positive_decimal("principal", principal)
    _require_positive_decimal("annual_rate", annual_rate)
    _require_positive_int("months", months)

    r = annual_rate / MONTHS_PER_YEAR
    installment = principal * r / (1 - (1 + r) ** -months)
    return installment.quantize(CENT, rounding=ROUND_HALF_UP)


def debt_burden_ratio(
    existing_obligations: Decimal, installment: Decimal, net_monthly_income: Decimal
) -> Decimal:
    """(existing obligations + new instalment) / net monthly income (CP-2).

    Returned unrounded so the limit check in CP-4.1 compares the exact value;
    round only when displaying it.
    """
    _require_non_negative_decimal("existing_obligations", existing_obligations)
    _require_positive_decimal("installment", installment)
    _require_positive_decimal("net_monthly_income", net_monthly_income)

    return (existing_obligations + installment) / net_monthly_income


def max_eligible_amount(
    net_monthly_income: Decimal,
    existing_obligations: Decimal,
    max_dbr: Decimal,
    annual_rate: Decimal,
    months: int,
) -> Decimal:
    """Largest loan whose instalment keeps the DBR at the maximum (CP-4.3).

    Inverts the instalment formula, P = I x (1 - (1 + r)^-n) / r, then rounds
    down to the nearest EGP 1,000. Returns 0 when existing obligations already
    use up the whole allowance.
    """
    _require_positive_decimal("net_monthly_income", net_monthly_income)
    _require_non_negative_decimal("existing_obligations", existing_obligations)
    _require_positive_decimal("max_dbr", max_dbr)
    _require_positive_decimal("annual_rate", annual_rate)
    _require_positive_int("months", months)

    max_installment = net_monthly_income * max_dbr - existing_obligations
    if max_installment <= 0:
        return Decimal("0")

    r = annual_rate / MONTHS_PER_YEAR
    principal = max_installment * (1 - (1 + r) ** -months) / r
    steps = (principal / ELIGIBLE_AMOUNT_STEP).to_integral_value(rounding=ROUND_FLOOR)
    return steps * ELIGIBLE_AMOUNT_STEP


def age_at_maturity(date_of_birth: date, application_date: date, months: int) -> int:
    """Age in completed years on the due date of the final instalment (CP-2).

    Assumption: the disbursement date is not known when the application is
    assessed, so the first instalment is taken as due one month after the
    application date (PS-5). Instalment k then falls k months after the
    application, and the final one (k = months) falls `months` after it.
    """
    _require_positive_int("months", months)
    if date_of_birth >= application_date:
        raise InvalidApplication("date_of_birth must be before the application date")

    return age_on(date_of_birth, add_months(application_date, months))


def completed_months_between(start: date, end: date) -> int:
    """Whole months from start to end (1 Sep 2019 -> 3 Apr 2025 is 67).

    The largest k with add_months(start, k) <= end, so month ends follow the
    same rule as add_months: 31 Jan -> 28 Feb counts as one month.
    """
    if start > end:
        raise InvalidApplication("start date must not be after end date")
    months = (end.year - start.year) * MONTHS_PER_YEAR + end.month - start.month
    if add_months(start, months) > end:
        months -= 1
    return months


def age_on(date_of_birth: date, on: date) -> int:
    """Completed years between date_of_birth and `on`."""
    had_birthday = (on.month, on.day) >= (date_of_birth.month, date_of_birth.day)
    return on.year - date_of_birth.year - (0 if had_birthday else 1)


def add_months(start: date, months: int) -> date:
    """Same day `months` later; clamps to the month's last day (31 Jan + 1 = 28/29 Feb)."""
    month_index = start.month - 1 + months
    year = start.year + month_index // MONTHS_PER_YEAR
    month = month_index % MONTHS_PER_YEAR + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


# --- Input checks ---------------------------------------------------------------


def _require_decimal(name: str, value: object) -> Decimal:
    # Floats (and ints) are rejected on purpose: callers convert once, explicitly.
    if not isinstance(value, Decimal):
        raise InvalidApplication(f"{name} must be a Decimal, got {type(value).__name__}")
    if not value.is_finite():
        raise InvalidApplication(f"{name} must be a finite number")
    return value


def _require_positive_decimal(name: str, value: object) -> None:
    if _require_decimal(name, value) <= 0:
        raise InvalidApplication(f"{name} must be greater than zero")


def _require_non_negative_decimal(name: str, value: object) -> None:
    if _require_decimal(name, value) < 0:
        raise InvalidApplication(f"{name} must not be negative")


def _require_positive_int(name: str, value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidApplication(f"{name} must be a whole number")
    if value <= 0:
        raise InvalidApplication(f"{name} must be greater than zero")
