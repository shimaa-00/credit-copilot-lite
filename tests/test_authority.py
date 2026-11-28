from decimal import Decimal

import pytest

from copilot_domain.authority import ensure_can_approve, required_approver
from copilot_domain.errors import AuthorityLimitExceeded
from copilot_domain.models import ApproverRole, Recommendation

D = Decimal
OFFICER = ApproverRole.CREDIT_OFFICER
SENIOR = ApproverRole.SENIOR_CREDIT_OFFICER
HEAD = ApproverRole.HEAD_OF_CONSUMER_CREDIT


@pytest.mark.parametrize(
    ("amount", "role"),
    [
        ("250000", OFFICER),  # exactly the limit
        ("250001", SENIOR),
        ("500000", SENIOR),
        ("500001", HEAD),
        ("1000000", HEAD),
    ],
)
def test_lowest_role_that_can_approve(amount, role):
    assert required_approver(Recommendation.APPROVE, D(amount)) == role


def test_referred_applications_need_a_senior_officer_even_when_small():
    assert required_approver(Recommendation.REFER, D("50000")) == SENIOR


def test_a_decline_can_be_confirmed_by_a_credit_officer():
    assert required_approver(Recommendation.DECLINE, None) == OFFICER


def test_credit_officer_cannot_approve_300000():
    # Scenario S6.
    with pytest.raises(AuthorityLimitExceeded):
        ensure_can_approve(OFFICER, D("300000"))


def test_senior_officer_can_approve_300000():
    ensure_can_approve(SENIOR, D("300000"))  # does not raise


def test_nobody_can_approve_above_1_million():
    with pytest.raises(AuthorityLimitExceeded):
        required_approver(Recommendation.APPROVE, D("1000001"))
