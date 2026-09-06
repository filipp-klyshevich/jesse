from containers.scraped_job import ScrapedJob


def remove_seen_ids(job_ids, website, database):
	selected_rows = database.select_rows_where(
		"job_id",
		website=[website],
		job_id=job_ids
		)

	seen_ids = [row[0] for row in selected_rows]
	remaining = [j for j in job_ids if j not in seen_ids]
	filtered_out = [j for j in job_ids if j in seen_ids]

	return remaining, filtered_out


def is_blacklisted(scraped_job, candidate_profile):
	blacklisted = candidate_profile.get_static_data("FILTER-BLACKLIST")
	return scraped_job.publisher in blacklisted


def find_duplicate(scraped_job, candidate_profile, database):
	print(f"Looking for possible duplicates of {scraped_job.title}")

	# Selecting same company roles
	selected_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_title",
		normalized_publisher=[scraped_job.normalized_publisher()]
	)

	dupes = [row for row in selected_rows if row[3] == scraped_job.normalized_title()]

	return ScrapedJob(dupes[0][0], dupes[0][1], dupes[0][2], "") if dupes else None