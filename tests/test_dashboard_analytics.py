"""Automated tests for Dashboard KPIs and Analytics Chart API aggregations."""

from datetime import date


def test_dashboard_totals_and_top_category(client, register_and_login, add_expense_record):
    register_and_login()
    today = date.today()
    add_expense_record("250.00", "Food", "Dinner out", today)
    add_expense_record("150.00", "Food", "Breakfast", today)
    add_expense_record("1000.00", "Rent", "Monthly rent", today)

    resp = client.get("/dashboard")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "1,400.00" in html
    assert "Rent" in html


def test_analytics_api_calculations(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("100.00", "Food", "Jan meal", date(2026, 1, 5))
    add_expense_record("200.00", "Food", "Jan groceries", date(2026, 1, 12))
    add_expense_record("500.00", "Vacations", "Trip ticket", date(2026, 2, 20))
    add_expense_record("300.00", "Food", "Prev year meal", date(2025, 1, 10))

    resp = client.get("/analytics/api/summary?year=2026&month=1")
    assert resp.status_code == 200
    data = resp.get_json()

    assert data["selected_year"] == 2026
    assert data["previous_year"] == 2025
    assert data["summary"]["year_total"] == 800.0
    assert data["summary"]["prev_year_total"] == 300.0
    assert data["summary"]["month_total"] == 300.0
    assert data["summary"]["top_category"] == "Vacations"

    # Monthly bar check: Jan=300, Feb=500
    assert data["monthly_bar"]["values"][0] == 300.0
    assert data["monthly_bar"]["values"][1] == 500.0

    # Daily line check: day 5=100, day 12=200
    assert data["daily_line"]["values"][4] == 100.0
    assert data["daily_line"]["values"][11] == 200.0

    # Year-over-year comparison
    assert data["year_comparison"]["previous_values"][0] == 300.0
    assert data["year_comparison"]["current_values"][0] == 300.0


def test_analytics_page_renders(client, register_and_login):
    register_and_login()
    resp = client.get("/analytics")
    assert resp.status_code == 200
    assert b"Expense Analytics" in resp.data
    assert b"categoryPieChart" in resp.data
    assert b"dailyLineChart" in resp.data
