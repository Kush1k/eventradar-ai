from datetime import date, datetime, timedelta, timezone


INDIA_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="IST")


def now_in_india() -> datetime:
    return datetime.now(INDIA_TIMEZONE)


def today_in_india() -> date:
    return now_in_india().date()
