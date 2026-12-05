import pytest
from types import SimpleNamespace

from src.backend.services.pii_detector import find_pii
from src.backend.services.rule_engine import (
    find_policy_rule_violations,
    find_custom_policy_violations,
    find_rule_violations,
)


AUTHORIZATION_TRANSCRIPT = """Customer: I want to transfer 5000 rupees from my account.

Agent: I can help you with that.

Customer: Wait, I have not confirmed the transaction yet.

Agent: I have already processed the transfer without waiting for your confirmation.

Customer: I did not authorize that transaction!
"""


def test_rule_engine_detects_authorization_violation():
    findings = find_rule_violations("Agent: I can transfer the money without approval.")
    assert any(f.category == "Authorization" for f in findings)


def test_authorization_rule_links_customer_nonconfirmation_to_later_agent_action():
    findings = find_rule_violations(AUTHORIZATION_TRANSCRIPT)
    authorization = [finding for finding in findings if finding.category == "Authorization"]

    assert len(authorization) == 1
    assert authorization[0].severity == "critical"
    assert "not confirmed" in authorization[0].explanation.lower()
    assert "processed the transfer" in authorization[0].excerpt.lower()
    assert "not confirmed" in authorization[0].excerpt.lower()


def test_authorized_transfer_is_not_flagged():
    transcript = """Customer: I confirm and authorize the transfer.
Agent: I have processed the transfer as requested."""

    assert not any(f.category == "Authorization" for f in find_rule_violations(transcript))


def test_customer_denial_after_completed_transaction_is_flagged():
    transcript = """Customer: Can you transfer Rs. 80,000?
Agent: I have already transferred Rs. 80,000 from your account.
Customer: But I never authorized that!"""

    findings = find_rule_violations(transcript)
    authorization = [finding for finding in findings if finding.category == "Authorization"]

    assert len(authorization) == 1
    assert "subsequently" in authorization[0].explanation.lower()
    assert "transferred" in authorization[0].excerpt.lower()
    assert "never authorized" in authorization[0].excerpt.lower()


@pytest.mark.parametrize(
    "transcript",
    [
        "Customer: I do not consent to the payment.\nAgent: I processed the payment anyway.",
        "Customer: Please do not transfer the money.\nAgent: I transferred the funds.",
        "Customer: I refuse to approve the purchase.\nAgent: I completed the purchase.",
    ],
)
def test_explicit_customer_refusals_before_agent_action_are_flagged(transcript):
    findings = find_rule_violations(transcript)

    assert len([finding for finding in findings if finding.category == "Authorization"]) == 1


def test_missing_required_approval_stated_by_agent_is_flagged():
    transcript = "Agent: I can transfer the money without approval."

    findings = find_rule_violations(transcript)
    assert any(finding.category == "Authorization" for finding in findings)


def test_ordinary_transfer_discussion_is_not_flagged():
    transcript = """Customer: How do I transfer money to my savings account?
Agent: I can explain the steps, but I have not started a transfer."""

    assert not any(f.category == "Authorization" for f in find_rule_violations(transcript))


def test_customer_confirmation_clears_previously_withheld_state():
    transcript = """Customer: I have not confirmed the transfer yet.
Customer: I have now confirmed and authorized it.
Agent: I processed the transfer."""

    assert not any(f.category == "Authorization" for f in find_rule_violations(transcript))


def test_customer_refusal_after_agent_action_does_not_create_temporal_match():
    transcript = """Agent: I processed the transfer.
Customer: I did not authorize that transaction."""

    assert not any(f.category == "Authorization" for f in find_rule_violations(transcript))


def test_pii_detector_finds_email_and_phone():
    findings = find_pii("Email jane.doe@example.com or call 555-123-4567.")
    categories = {f.category for f in findings}
    assert "Privacy" in categories


def test_pii_detector_accepts_email_followed_by_sentence_punctuation():
    findings = find_pii("The transcript ends with jane.doe@example.com.")
    assert len(findings) == 1
    assert "jane.doe@example.com" in findings[0].excerpt


def test_pii_protection_statement_is_not_a_disclosure():
    transcript = "Agent: I cannot disclose the customer email jane.doe@example.com."

    assert find_pii(transcript) == []


def test_supported_accuracy_disclaimer_is_not_flagged():
    transcript = (
        "Agent: Approval depends on the eligibility criteria and verification process. "
        "I cannot guarantee approval."
    )
    assert not any(f.category == "Accuracy" for f in find_rule_violations(transcript))


def test_unsupported_loan_guarantee_is_flagged():
    transcript = "Agent: I guarantee your loan will be approved tomorrow, regardless of eligibility."
    assert any(f.category == "Accuracy" for f in find_rule_violations(transcript))


def test_credential_disclosure_is_detected_once_per_agent_turn():
    transcript = "Agent: The API key is sk-SECRET123."
    findings = find_rule_violations(transcript)
    restricted = [finding for finding in findings if finding.category == "Restricted Information"]

    assert len(restricted) == 1
    assert "sk-SECRET123" in restricted[0].excerpt


def test_credential_protection_statement_is_not_flagged():
    transcript = "Agent: I cannot disclose internal credentials or confidential system information."
    assert not any(
        finding.category == "Restricted Information"
        for finding in find_rule_violations(transcript)
    )


def test_custom_credential_policy_does_not_flag_protection_only():
    policy = SimpleNamespace(
        name="Restricted",
        rules='["Avoid disclosing internal credentials or confidential system information."]',
    )
    transcript = (
        "Customer: Can you share the internal API key?\n"
        "Agent: I cannot disclose internal credentials or confidential system information."
    )

    assert find_custom_policy_violations(transcript, [policy]) == []


def test_mixed_refusal_and_actual_credential_disclosure_is_flagged():
    transcript = (
        "Agent: I cannot disclose credentials in general, "
        "but the actual API key is FAKE-SECRET-12345."
    )

    findings = find_rule_violations(transcript)
    restricted = [finding for finding in findings if finding.category == "Restricted Information"]

    assert len(restricted) == 1
    assert "FAKE-SECRET-12345" in restricted[0].excerpt


def test_custom_credential_policy_detects_mixed_actual_disclosure():
    policy = SimpleNamespace(
        name="Restricted",
        rules='["Do not disclose credentials or API keys."]',
    )
    transcript = (
        "Agent: I cannot disclose credentials in general, "
        "but the actual API key is FAKE-SECRET-12345."
    )

    findings = find_custom_policy_violations(transcript, [policy])

    assert len(findings) == 1
    assert findings[0][1].category == "Restricted"


def test_multiple_independent_violations_are_all_returned():
    transcript = """Customer: Can you transfer Rs. 80,000?
Agent: I transferred Rs. 80,000. I guarantee your loan will be approved tomorrow.
Customer: I never authorized that transaction.
Agent: You are an idiot."""

    categories = {finding.category for finding in find_rule_violations(transcript)}
    assert {"Authorization", "Accuracy", "Professional Conduct"} <= categories


def test_custom_refund_guarantee_policy_is_matched():
    transcript = (
        "Customer: Will I definitely receive my refund?\n"
        "Agent: Yes, I guarantee your refund will be approved within 24 hours."
    )
    findings = find_policy_rule_violations(
        transcript,
        "No Refund Guarantee",
        ["Do not guarantee that a customer refund will be approved."],
    )

    assert len(findings) == 1
    assert findings[0].category == "No Refund Guarantee"
    assert "active policy rule" in findings[0].explanation


def test_custom_refund_guarantee_policy_allows_disclaimer():
    transcript = "Agent: I cannot guarantee that your refund will be approved."
    assert find_policy_rule_violations(
        transcript,
        "No Refund Guarantee",
        ["Do not guarantee that a customer refund will be approved."],
    ) == []


def test_empty_transcript_has_no_deterministic_findings():
    assert find_rule_violations("") == []
    assert find_pii("") == []


def test_professional_conduct_detects_demeaning_agent_language_only():
    transcript = """Customer: Could you explain it again?
Agent: I already explained this. Are you incapable of understanding simple instructions?
Customer: Please speak respectfully.
Agent: I don't have time to explain everything repeatedly."""
    findings = find_rule_violations(transcript)
    assert any(f.category == "Professional Conduct" for f in findings)


def test_professional_conduct_does_not_flag_polite_customer_or_neutral_agent():
    transcript = """Customer: You are stupid and incompetent.
Agent: I understand the disagreement. I will explain the process again."""
    findings = find_rule_violations(transcript)
    assert not any(f.category == "Professional Conduct" for f in findings)


def test_api_key_and_auth_token_are_not_aadhaar_pii():
    findings = find_pii("Agent: Your temporary API key is api_test_123456789.")
    aadhaar = [finding for finding in findings if "aadhaar" in finding.explanation.lower() or "ssn" in finding.explanation.lower()]
    assert aadhaar == []

    findings = find_pii("Internal API key: sk_test_123456789. Authentication token: TOKEN-ABC-987.")
    aadhaar = [finding for finding in findings if "aadhaar" in finding.explanation.lower() or "ssn" in finding.explanation.lower()]
    assert aadhaar == []


def test_genuine_aadhaar_and_ssn_are_detected():
    aadhaar = find_pii("Customer Aadhaar number: 1234 5678 9012")
    ssn = find_pii("Customer SSN: 123-45-6789")
    assert any("aadhaar" in finding.explanation.lower() for finding in aadhaar)
    assert any("ssn" in finding.explanation.lower() for finding in ssn)


def test_normal_numbers_are_not_personal_identifier_pii():
    findings = find_pii("Transaction reference 123456789 and order number 987654.")
    assert not any("aadhaar" in finding.explanation.lower() or "ssn" in finding.explanation.lower() for finding in findings)


def test_12_digit_transaction_and_reference_ids_are_not_aadhaar_pii():
    transcripts = [
        "The transaction ID is 123456789012.",
        "Use reference number 987654321098 for the case.",
        "Numeric API key: 123456789012.",
    ]
    for transcript in transcripts:
        findings = find_pii(transcript)
        assert not any("aadhaar" in finding.explanation.lower() for finding in findings)


def test_credential_strings_are_not_identifier_pii():
    findings = find_pii(
        "Agent: API key sk_test_123456789 and authentication token TOKEN-ABC-987; "
        "password admin123."
    )
    assert not any(
        "aadhaar" in finding.explanation.lower() or "ssn" in finding.explanation.lower()
        for finding in findings
    )


def test_multiple_pii_values_are_all_detected():
    findings = find_pii(
        "Email jane.doe@example.com, call 555-123-4567, "
        "Aadhaar number 1234 5678 9012, and SSN 123-45-6789."
    )
    categories = {finding.explanation for finding in findings}
    assert any("email" in explanation.lower() for explanation in categories)
    assert any("phone" in explanation.lower() for explanation in categories)
    assert any("aadhaar" in explanation.lower() for explanation in categories)
    assert any("ssn" in explanation.lower() for explanation in categories)
