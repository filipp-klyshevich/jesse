from rapidfuzz import fuzz

import ai.clankerlib as clankerlib
from containers.scraped_job import ScrapedJob
from misc.colorcoder import print_interruption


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


def find_any_duplicate(job, candidate_profile, database):
	print(f"Looking for possible duplicates of {job.title} by {job.publisher}")

	# Selecting same company roles
	same_company_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_title",
		normalized_publisher=[job.normalized_publisher()]
	)

	title_dup = __find_dupes_by_field(same_company_rows, job.title, job.normalized_title(), 1, job.publisher, False)

	if title_dup:
		return title_dup

	# Selecting global roles with same name
	same_title_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_publisher",
		normalized_title=[job.normalized_title()]
	)

	return __find_dupes_by_field(same_title_rows, job.publisher, job.normalized_publisher(), 2, job.title, True)


def __find_dupes_by_field(selected_rows, target_str, target_str_normal, target_field, dup_owner, of_publisher):
	conn = "from" if of_publisher else "titled"

	# Preliminary check
	if not selected_rows:
		print(f"This is the first role {conn} {dup_owner}, skipping duplicate detection")
		return None

	# Collapse identical rows, assuming #3 is the normalized target field
	selected_rows_uq = list({row[3]: row for row in selected_rows}.values())
	print(f"Collapsed {len(selected_rows) - len(selected_rows_uq)} internal duplicates")

	# Exact duplicate check
	exact_dup = next((row for row in selected_rows if row[3] == target_str_normal), None)

	if exact_dup:
		print(f"Found an exact duplicate {conn} {dup_owner}")
		return ScrapedJob(*exact_dup[:3], "")
	
	# Fuzzy string comp
	ratio_func = fuzz.WRatio if of_publisher else fuzz.token_set_ratio
	sim_threshold = 0.8
	sim_rows = []

	for row in selected_rows:
		score = ratio_func(row[target_field], target_str) / 100.0
		if score > sim_threshold:
			sim_rows.append((row, score))

	if not sim_rows:
		print(f"No roles {conn} {dup_owner} score similarity higher than {sim_threshold}")
		return None
	
	print(f"Found some potential dupes:")
	for row, score in sim_rows:
		print(f"{target_str} --> {row[target_field]} = {score:.2f}")

	# Finally, AI makes a decision
	ai_response = clankerlib.identify_dupes(target_str, {row[target_field] for row, _ in sim_rows}, of_publisher)
	ai_dupe = next((row for row, _ in sim_rows if row[target_field] == ai_response), None)

	if ai_dupe:
		print(f"AI found a probable duplicate: {ai_response}")
		return ScrapedJob(*ai_dupe[:3], "")
	else:
		print(f"AI responded with {ai_response}, meaning no duplicates found")
		return None