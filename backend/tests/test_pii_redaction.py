from app.services.pii_redaction import redact_text


def test_local_redacts_email():
    result = redact_text("Contact john@example.com for details")
    assert "[REDACTED_EMAIL]" in result.text
    assert "john@example.com" not in result.text


def test_local_redacts_account_number():
    result = redact_text("Transfer from account 1234567890123456")
    assert "1234567890123456" not in result.text
