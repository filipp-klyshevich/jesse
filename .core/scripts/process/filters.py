from rapidfuzz import fuzz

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


def find_any_duplicate(scraped_job, candidate_profile, database):
	print(f"Looking for possible duplicates of {scraped_job.title}")

	# Selecting same company roles
	selected_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_title",
		normalized_publisher=[scraped_job.normalized_publisher()]
	)

	if not selected_rows:
		print(f"This is the first role from {scraped_job.publisher}, skipping duplicate detection")
		return None

	# Obviously, trying for exact matches
	exact_duplicates = [row for row in selected_rows if row[3] == scraped_job.normalized_title()]

	if exact_duplicates:
		print(f"Found {len(exact_duplicates)} exact duplicates from {scraped_job.publisher}")
		dup = exact_duplicates[0]
		return ScrapedJob(dup[0], dup[1], dup[2], "")

	# Trying for character similarity with RapidFuzz
	sim_threshold = 0.7 # arbitrary, TODO: select a better one
	sim_rows = {
		row: fuzz.token_set_ratio(row[1], scraped_job.title)
		for row in selected_rows
		if fuzz.token_set_ratio(row[1], scraped_job.title) > sim_threshold
	}

	if not sim_rows:
		print(f"No roles from {scraped_job.publisher} score similarity higher than {sim_threshold}")
		return None
	
	print(f"Found some similar titles:")
	for sim_row, score in sim_rows:
		print(f"{scraped_job.title} --> {sim_row[1]} = {score:.2f}")

	# Lastly, outsourcing the decision to AI