from app.core.money_format import format_money


def test_inr_uses_lakhs_and_crores():
    assert format_money(250_425.99, "INR") == "₹2.50 L"
    assert format_money(15_000_000, "INR") == "₹1.50 Cr"
    assert format_money(45_000, "INR") == "₹45,000"


def test_usd_uses_millions_and_billions():
    assert format_money(3_500_000, "USD") == "$3.50M"
    assert format_money(2_000_000_000, "USD") == "$2B"
    assert format_money(12_500, "USD") == "$12,500"


def test_negative_amounts_keep_sign():
    assert format_money(-125_000, "INR").startswith("-₹")
    assert format_money(-2_500_000, "USD").startswith("-$")
