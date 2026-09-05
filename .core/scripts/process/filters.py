def remove_seen_ids(job_ids, website, database):
	selected_rows = database.select_rows_where(
		"job_id",
		website=[website],
		job_id=job_ids
		)

	seen_ids = [row[0] for row in selected_rows]
	remaining = [j for j in job_ids if j not in seen_ids]
	filtered_out = [j for j in job_ids if j in seen_ids]

	print(f"Found {len(selected_rows)} rows with seen ids")
	print("Seen ids: " + ", ".join(filtered_out))
	print("New ids: " + ", ".join(remaining))

	return remaining, filtered_out


def remove_blacklisted(scraped_jobs, candidate_profile):
	blacklisted = candidate_profile.get_static_data("FILTER-BLACKLIST")
	remaining = [j for j in scraped_jobs if j.publisher not in blacklisted]
	filtered_out = [j for j in scraped_jobs if j.publisher in blacklisted]

	print(f"Filtered out {len(filtered_out)} job from blacklisted companies")

	return remaining, filtered_out


def remove_duplicates(scraped_jobs, candidate_profile, database):
	remaining = []
	filtered_out = []

	for job in scraped_jobs:
		selected_rows = database.select_recent_rows_where(
			candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
			"normalized_title",
			normalized_publisher=[job.normalized_publisher()]
		)

		print(f"Found {len(selected_rows)} same company jobs for {job.normalized_title()}")
		for row in selected_rows:
			print(f"Duplicate: {row[0]}")

		other_roles = [row[0] for row in selected_rows]

		if job.normalized_title() in other_roles:
			filtered_out.append(job)
		else:
			remaining.append(job)

	return remaining, filtered_out