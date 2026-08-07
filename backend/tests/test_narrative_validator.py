from app.services.narrative_validator import validate_narrative


def test_validates_runway_absolute_value():
    analysis = {
        "metrics": {"runway_days": -7, "cash_position": -27985.97, "burn_rate_daily": 3729.69},
        "forecast": {"horizons": {"30": {"projected_balance": -67067.63}}},
        "anomalies": [],
        "recurring_expenses": [],
        "quality_score": 100.0,
    }
    narrative = "Runway is 7 days based on current burn rate of 3729.69 per day."
    validated, errors = validate_narrative(narrative, analysis)
    assert validated is True
    assert errors == []


def test_rejects_fabricated_number():
    analysis = {"metrics": {"cash_position": 1000.0}, "forecast": {}, "anomalies": []}
    narrative = "Cash position is $5000."
    validated, errors = validate_narrative(narrative, analysis)
    assert validated is False
    assert errors
