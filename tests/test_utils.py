from app.utils import calculate_total, format_amount, format_date, safe_filename


def test_calculate_total_includes_every_item():
    items = [{"amount": 100}, {"amount": 250.5}, {"amount": 49.5}]
    assert calculate_total(items) == 400


def test_calculate_total_is_exact_for_money():
    # Accountants complained that totals like 0.30000000000000004 appear in the database.
    items = [{"amount": 0.1}, {"amount": 0.2}]
    assert calculate_total(items) == 0.3


def test_format_amount_keeps_two_decimals():
    assert format_amount(1500.5) == "1,500.50"
    assert format_amount(25000) == "25,000.00"


def test_format_date_day_month_year():
    assert format_date("2026-12-03") == "03/12/2026"


def test_safe_filename_for_english_name():
    name = safe_filename("Rahim Uddin")
    assert name.endswith(".docx")
    assert "Rahim_Uddin" in name


def test_safe_filename_never_empty_and_unique_for_bangla_names():
    a = safe_filename("রহিম উদ্দিন")
    b = safe_filename("করিম হোসেন")
    assert a != ".docx" and b != ".docx"
    assert a != b
