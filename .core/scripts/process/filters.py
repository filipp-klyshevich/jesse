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
		"job_id", "title", "publisher", "url", "desc", "normalized_title", # All needed for unpacking with from_row
		normalized_publisher=[scraped_job.normalized_publisher()]
	)

	dup_entries = [row for row in selected_rows if row[5] == scraped_job.normalized_title()]

	return ScrapedJob.from_row(dup_entries[0]) if dup_entries else None