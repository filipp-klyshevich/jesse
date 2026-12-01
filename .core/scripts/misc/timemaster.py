from datetime import datetime, timezone, timedelta


# Formats datetime into YYYY-MM-DDTHH:MM:SSZ
def __format_date_time(dt):
	return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def curr_date_time(formatted=True):
	curr_dt = datetime.now(timezone.utc)
	return __format_date_time(curr_dt) if formatted else curr_dt


def past_date_time(days_ago, formatted=True):
	past_dt = datetime.now(timezone.utc) - timedelta(days=days_ago)
	return __format_date_time(past_dt) if formatted else past_dt


def get_formatted_cover_date():
	now = datetime.now()
	day = now.day
	suffix = "th" if 10 < day % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
	return f"{now:%B} {day}{suffix}, {now.year}"