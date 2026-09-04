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


def remove_blacklisted(scraped_jobs, candidate_profile):
	blacklisted = candidate_profile.get_static_data("FILTER-BLACKLIST")
	remaining = [j for j in scraped_jobs if j.publisher not in blacklisted]
	filtered_out = [j for j in scraped_jobs if j.publisher in blacklisted]

	return remaining, filtered_out


def remove_duplicates(scraped_jobs, candidate_profile, database):
	for job in scraped_jobs:
		selected_rows = database.select_recent_rows_where(
			candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
			"normalized_title",
			normalized_publisher=[job.normalized_publisher()]
		)

		print(f"Found {len(selected_rows)} same company jobs for {job.normalized_title()}")

	return scraped_jobs, []