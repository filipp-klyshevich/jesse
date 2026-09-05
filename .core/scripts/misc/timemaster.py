from datetime import datetime, timezone, timedelta


# Formats datetime into YYYY-MM-DDTHH:MM:SSZ
def __format_date_time(dt):
	return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def curr_date_time():
	return __format_date_time(datetime.now(timezone.utc))


def past_date_time(days_ago):
	return __format_date_time(datetime.now(timezone.utc) - timedelta(days=days_ago))