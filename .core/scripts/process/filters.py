from rapidfuzz import fuzz

import ai.clankerlib as clankerlib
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
	return scraped_job.publisher in blacklisted or scraped_job.normalized_publisher() in blacklisted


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
	exact_dup = next(
		iter([row for row in selected_rows if row[3] == scraped_job.normalized_title()]),
	None)

	if exact_dup:
		print(f"Found an exact duplicate from {scraped_job.publisher}")
		return ScrapedJob(exact_dup[0], exact_dup[1], exact_dup[2], "")

	# Removing internal duplicates among selected rows
	selected_rows_uq = list({row[3]: row for row in selected_rows}.values())
	print(f"Collapsed {len(selected_rows) - len(selected_rows_uq)} internal duplicates")

	# Trying for character similarity with RapidFuzz
	sim_threshold = 0.8 # Chosen through testing, goal: high precision
	sim_rows = []

	for row in selected_rows_uq:
		score = fuzz.token_set_ratio(row[1], scraped_job.title) / 100.0
		if score > sim_threshold:
			sim_rows.append((row, score))

	if not sim_rows:
		print(f"No roles from {scraped_job.publisher} score similarity higher than {sim_threshold}")
		return None
	
	print(f"Found some similar titles:")
	for row, score in sim_rows:
		print(f"{scraped_job.title} --> {row[1]} = {score:.2f}")

	# Lastly, outsourcing the decision to AI
	ai_response = clankerlib.identify_dupes(scraped_job.title, {row[1] for row, _ in sim_rows})
	ai_dupe = next(
		iter([row for row, _ in sim_rows if row[1] == ai_response]),
	None)

	if ai_dupe:
		print(f"AI found a probable duplicate title: {ai_response}")
		return ScrapedJob(ai_dupe[0], ai_dupe[1], ai_dupe[2], "")
	else:
		print(f"AI responded with {ai_response}, meaning no duplicates found")
		return None