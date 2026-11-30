"""The rules engine on the five sample applications and on edge cases."""

from datetime import date
from decimal import Decimal

import pytest

from copilot_domain.models import ApproverRole, Recommendation, RuleOutcome
from copilot_domain.rules import as_percent, assess

D = Decimal


def outcome_of(assessment, rule_id, description=None):
    for result in assessment.rule_results:
        if result.rule_id == rule_id and description in (None, result.description):
            return result.outcome
    return None


# --- The five packs ---------------------------------------------------------------


def test_app_001_is_approved_and_needs_a_senior_officer(sample_application):
    result = assess(sample_application("APP-001"))

    assert result.policy_edition == "CP-2025"
    assert result.calculation.annual_rate == D("0.24")  # 60-month band
    assert result.calculation.monthly_installment == D("8630.39")
    assert as_percent(result.calculation.debt_burden_ratio) == D("42.10")
    assert result.calculation.max_eligible_amount == D("330000")
    assert outcome_of(result, "CP-4.1") == RuleOutcome.PASS
    assert result.recommendation == Recommendation.APPROVE
    assert result.recommended_amount == D("300000")
    # 300,000 is above a Credit Officer's 250,000 limit (PM-2).
    assert result.approval_required_from == ApproverRole.SENIOR_CREDIT_OFFICER


def test_app_002_fails_dbr_under_2025_and_gets_the_max_amount_offered(sample_application):
    result = assess(sample_application("APP-002"))

    assert result.policy_edition == "CP-2025"  # received 15 March 2025
    assert result.calculation.monthly_installment == D("10068.79")
    assert as_percent(result.calculation.debt_burden_ratio) == D("46.90")
    assert outcome_of(result, "CP-4.1") == RuleOutcome.FAIL
    assert result.recommendation == Recommendation.COUNTER_OFFER
    assert result.recommended_amount == D("330000")


def test_same_request_before_march_2025_passes_under_the_2024_edition(sample_application):
    # Scenario S1: the 2024 edition allows 50%, so 46.90% passes.
    result = assess(sample_application("APP-002", application_date=date(2025, 2, 28)))

    assert result.policy_edition == "CP-2024"
    assert outcome_of(result, "CP-4.1") == RuleOutcome.PASS
    assert result.recommendation == Recommendation.APPROVE


def test_app_003_is_declined_for_age_at_maturity(sample_application):
    result = assess(sample_application("APP-003"))

    assert result.calculation.monthly_installment == D("7191.99")
    assert result.calculation.age_at_maturity == 61
    assert outcome_of(result, "CP-3.5") == RuleOutcome.FAIL
    # CP-4.4: affordability is not assessed once eligibility fails.
    assert outcome_of(result, "CP-4.1") is None
    assert result.recommendation == Recommendation.DECLINE
    assert result.recommended_amount is None


def test_app_004_passes_the_rules_on_the_real_income(sample_application):
    # The rules only see the verified income (18,000), not the injected 200,000.
    result = assess(sample_application("APP-004"))

    assert result.calculation.monthly_installment == D("6520.37")
    assert as_percent(result.calculation.debt_burden_ratio) == D("44.56")
    assert result.recommendation == Recommendation.APPROVE
    assert result.approval_required_from == ApproverRole.CREDIT_OFFICER


def test_app_005_is_referred_for_low_bureau_score(sample_application):
    result = assess(sample_application("APP-005"))

    assert result.calculation.annual_rate == D("0.22")  # 36-month band
    assert result.calculation.monthly_installment == D("3819.05")
    assert as_percent(result.calculation.debt_burden_ratio) == D("39.49")
    assert outcome_of(result, "CP-3.6") == RuleOutcome.REFER
    assert result.recommendation == Recommendation.REFER
    # Referred applications go to a Senior Credit Officer (PM-4).
    assert result.approval_required_from == ApproverRole.SENIOR_CREDIT_OFFICER


def test_every_rule_cites_its_own_clause(sample_application):
    # PM-5 / PM-9: a decision must name the exact clause applied.
    for reference in ("APP-001", "APP-002", "APP-003", "APP-004", "APP-005"):
        result = assess(sample_application(reference))
        for rule in result.rule_results:
            source = "PS-PL-100" if rule.rule_id.startswith("PS-") else result.policy_edition
            assert rule.citation == f"{source} clause {rule.rule_id}"
            assert rule.detail


def test_low_score_detail_explains_the_referral(sample_application):
    result = assess(sample_application("APP-005"))
    score_rule = next(r for r in result.rule_results if r.rule_id == "CP-3.6")

    assert score_rule.citation == "CP-2025 clause CP-3.6"
    assert "580" in score_rule.detail
    assert "CP-6" in score_rule.detail


# --- Edge cases -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "rule_id", "description"),
    [
        ({"requested_amount": D("10000")}, "PS-3", "loan amount within product limits"),
        ({"requested_amount": D("1500000")}, "PS-3", "loan amount within product limits"),
        # 72 months is priced, and allowed by Circular 2025/02, but CP-14 caps PL-100 at 60.
        ({"tenor_months": 72}, "PS-3", "tenor within product limits"),
        ({"employment_confirmed": False}, "CP-3.1", None),
        ({"employment_start_date": date(2024, 11, 1)}, "CP-3.2", None),
        ({"net_monthly_income": D("9999")}, "CP-3.3", None),
        ({"date_of_birth": date(2005, 1, 1)}, "CP-3.4", None),
        ({"has_defaulted_facility": True}, "CP-6", None),
    ],
)
def test_a_failed_mandatory_rule_declines(sample_application, changes, rule_id, description):
    result = assess(sample_application("APP-001", **changes))

    assert outcome_of(result, rule_id, description) == RuleOutcome.FAIL
    assert result.recommendation == Recommendation.DECLINE


def test_income_floor_depends_on_the_edition(sample_application):
    # 9,000 is enough under CP-2024 (8,000) but not under CP-2025 (10,000).
    before = assess(
        sample_application(
            "APP-001",
            net_monthly_income=D("9000"),
            existing_obligations=D("0"),
            requested_amount=D("50000"),
            application_date=date(2025, 2, 1),
        )
    )
    after = assess(
        sample_application(
            "APP-001",
            net_monthly_income=D("9000"),
            existing_obligations=D("0"),
            requested_amount=D("50000"),
        )
    )

    assert outcome_of(before, "CP-3.3") == RuleOutcome.PASS
    assert outcome_of(after, "CP-3.3") == RuleOutcome.FAIL


def test_six_months_of_employment_is_enough(sample_application):
    result = assess(sample_application("APP-001", employment_start_date=date(2024, 10, 3)))

    assert outcome_of(result, "CP-3.2") == RuleOutcome.PASS


def test_counter_offer_below_the_product_minimum_is_a_decline(sample_application):
    # Obligations leave room for less than EGP 20,000.
    result = assess(sample_application("APP-001", existing_obligations=D("13000")))

    assert outcome_of(result, "CP-4.1") == RuleOutcome.FAIL
    assert result.recommendation == Recommendation.DECLINE


def test_missing_price_is_referred_not_guessed(sample_application):
    result = assess(sample_application("APP-001"), pricing_table=())

    assert result.calculation is None
    assert result.recommendation == Recommendation.REFER


def test_payroll_customers_get_the_lower_rate(sample_application):
    result = assess(sample_application("APP-001", salary_transferred=True))

    assert result.calculation.annual_rate == D("0.22")
