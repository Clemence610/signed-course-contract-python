from datetime import date

from src.contract_service import deadline_status


def test_course_deadline_becomes_due_on_the_deadline_day() -> None:
    deadline = date(2026, 10, 28)
    assert deadline_status(deadline, date(2026, 10, 28)) == "due"
    assert deadline_status(deadline, date(2026, 10, 27)) == "open"
