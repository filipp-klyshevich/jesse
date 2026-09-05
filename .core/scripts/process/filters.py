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
	remaining = []
	filtered_out = []

	for job in scraped_jobs:
		print(f"Looking for possible duplicates of {job.title}")

		# Selecting same company roles
		selected_rows = database.select_recent_rows_where(
			candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
			"normalized_title", "publisher",
			normalized_publisher=[job.normalized_publisher()]
		)

		# Adding same company roles already seen in this batch
		possible_dupes = [row[0] for row in selected_rows]
		same_batch_dupes = [j.normalized_title() for j in (remaining + filtered_out) if j.normalized_publisher() == job.normalized_publisher()]
		possible_dupes.extend(same_batch_dupes)

		if same_batch_dupes:
			print(f"Also including {len(same_batch_dupes)} titles already processed in this batch")

		# Actual decision is here
		if job.normalized_title() in possible_dupes:
			filtered_out.append(job)
		else:
			remaining.append(job)

	return remaining, filtered_out