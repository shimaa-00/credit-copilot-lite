"""Apply the credit policy to an application (pipeline step 6).

Order follows CP-4.4: product limits and eligibility (CP-3, CP-6) first;
affordability (CP-4.1) only for applicants who pass all of them. Every rule
returns pass / fail / refer with the clause it comes from.
"""

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal

from copilot_domain.authority import required_approver
from copilot_domain.calculations import (
    age_at_maturity,
    age_on,
    completed_months_between,
    debt_burden_ratio,
    max_eligible_amount,
    monthly_installment,
)
from copilot_domain.errors import PricingNotFound
from copilot_domain.models import (
    Assessment,
    Calculation,
    LoanApplication,
    PolicyEdition,
    PricingBand,
    ProductLimits,
    Recommendation,
    RuleOutcome,
    RuleResult,
)
from copilot_domain.policies import PERSONAL_LOAN, POLICY_EDITIONS, PRICING_TABLE
from copilot_domain.policy_selector import select_annual_rate, select_policy_edition

PASS, FAIL, REFER = RuleOutcome.PASS, RuleOutcome.FAIL, RuleOutcome.REFER


def assess(
    application: LoanApplication,
    editions: Iterable[PolicyEdition] = POLICY_EDITIONS,
    product: ProductLimits = PERSONAL_LOAN,
    pricing_table: Iterable[PricingBand] = PRICING_TABLE,
) -> Assessment:
    edition = select_policy_edition(application.application_date, editions)
    calculation = _calculate(application, edition, pricing_table)

    results = [
        *_product_rules(application, edition, product),
        *_eligibility_rules(application, edition, calculation),
    ]
    if calculation is not None and all(r.outcome == PASS for r in results):
        results.append(_affordability_rule(edition, calculation))

    recommendation, amount = _recommend(results, calculation, application, product)
    return Assessment(
        application_reference=application.reference,
        policy_edition=edition.code,
        calculation=calculation,
        rule_results=tuple(results),
        recommendation=recommendation,
        recommended_amount=amount,
        approval_required_from=required_approver(recommendation, amount),
    )


def _calculate(
    app: LoanApplication, edition: PolicyEdition, pricing_table: Iterable[PricingBand]
) -> Calculation | None:
    try:
        band = select_annual_rate(app.tenor_months, app.salary_transferred, pricing_table)
    except PricingNotFound:
        return None

    installment = monthly_installment(app.requested_amount, band.annual_rate, app.tenor_months)
    return Calculation(
        annual_rate=band.annual_rate,
        monthly_installment=installment,
        debt_burden_ratio=debt_burden_ratio(
            app.existing_obligations, installment, app.net_monthly_income
        ),
        max_eligible_amount=max_eligible_amount(
            app.net_monthly_income,
            app.existing_obligations,
            edition.max_dbr,
            band.annual_rate,
            app.tenor_months,
        ),
        age_at_maturity=age_at_maturity(app.date_of_birth, app.application_date, app.tenor_months),
    )


def _product_rules(
    app: LoanApplication, edition: PolicyEdition, product: ProductLimits
) -> list[RuleResult]:
    cite = f"{product.code} clause PS-3"
    max_tenor = min(product.max_tenor_months, edition.max_tenor_months)
    amount_ok = product.min_amount <= app.requested_amount <= product.max_amount
    tenor_ok = product.min_tenor_months <= app.tenor_months <= max_tenor
    return [
        RuleResult(
            "PS-3",
            "loan amount within product limits",
            PASS if amount_ok else FAIL,
            f"requested EGP {app.requested_amount:,}; allowed "
            f"EGP {product.min_amount:,} to {product.max_amount:,}",
            cite,
        ),
        RuleResult(
            "PS-3",
            "tenor within product limits",
            PASS if tenor_ok else FAIL,
            f"requested {app.tenor_months} months; allowed "
            f"{product.min_tenor_months} to {max_tenor}",
            cite,
        ),
    ]


def _eligibility_rules(
    app: LoanApplication, edition: PolicyEdition, calculation: Calculation | None
) -> list[RuleResult]:
    def cite(clause: str) -> str:
        return f"{edition.code} clause {clause}"

    months_employed = completed_months_between(app.employment_start_date, app.application_date)
    age_now = age_on(app.date_of_birth, app.application_date)
    maturity_age = (
        calculation.age_at_maturity
        if calculation is not None
        else age_at_maturity(app.date_of_birth, app.application_date, app.tenor_months)
    )
    score_ok = app.bureau_score >= edition.min_bureau_score

    return [
        RuleResult(
            "CP-3.1",
            "employment confirmed",
            PASS if app.employment_confirmed else FAIL,
            "permanent, probation completed" if app.employment_confirmed else "not confirmed",
            cite("CP-3.1"),
        ),
        RuleResult(
            "CP-3.2",
            "employment duration",
            PASS if months_employed >= edition.min_employment_months else FAIL,
            f"{months_employed} months with current employer; "
            f"minimum {edition.min_employment_months}",
            cite("CP-3.2"),
        ),
        RuleResult(
            "CP-3.3",
            "minimum net monthly income",
            PASS if app.net_monthly_income >= edition.min_net_income else FAIL,
            f"EGP {app.net_monthly_income:,}; minimum EGP {edition.min_net_income:,}",
            cite("CP-3.3"),
        ),
        RuleResult(
            "CP-3.4",
            "minimum age at application",
            PASS if age_now >= edition.min_age_at_application else FAIL,
            f"age {age_now}; minimum {edition.min_age_at_application}",
            cite("CP-3.4"),
        ),
        RuleResult(
            "CP-3.5",
            "maximum age at maturity",
            PASS if maturity_age <= edition.max_age_at_maturity else FAIL,
            f"age {maturity_age} at final instalment; maximum {edition.max_age_at_maturity}",
            cite("CP-3.5"),
        ),
        # The minimum comes from CP-3.6; below it CP-6 says refer, never decline.
        RuleResult(
            "CP-3.6",
            "credit bureau score",
            PASS if score_ok else REFER,
            f"score {app.bureau_score}; minimum {edition.min_bureau_score}"
            + ("" if score_ok else "; below minimum is referred (CP-6)"),
            cite("CP-3.6"),
        ),
        RuleResult(
            "CP-6",
            "no facility in default",
            FAIL if app.has_defaulted_facility else PASS,
            "facility in default" if app.has_defaulted_facility else "none in default",
            cite("CP-6"),
        ),
    ]


def _affordability_rule(edition: PolicyEdition, calculation: Calculation) -> RuleResult:
    dbr = calculation.debt_burden_ratio
    return RuleResult(
        "CP-4.1",
        "maximum debt burden ratio",
        PASS if dbr <= edition.max_dbr else FAIL,
        f"DBR {as_percent(dbr)}%; maximum {as_percent(edition.max_dbr)}%",
        f"{edition.code} clause CP-4.1",
    )


def _recommend(
    results: list[RuleResult],
    calculation: Calculation | None,
    app: LoanApplication,
    product: ProductLimits,
) -> tuple[Recommendation, Decimal | None]:
    outcomes = {r.outcome for r in results if r.rule_id != "CP-4.1"}
    if FAIL in outcomes:
        return Recommendation.DECLINE, None
    if REFER in outcomes or calculation is None:
        # Missing price or a referral rule: a human decides, never a guess.
        return Recommendation.REFER, app.requested_amount

    affordability = next(r for r in results if r.rule_id == "CP-4.1")
    if affordability.outcome == PASS:
        return Recommendation.APPROVE, app.requested_amount
    if calculation.max_eligible_amount >= product.min_amount:
        return Recommendation.COUNTER_OFFER, calculation.max_eligible_amount
    return Recommendation.DECLINE, None


def as_percent(ratio: Decimal) -> Decimal:
    """0.421013 -> 42.10 (display only)."""
    return (ratio * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
