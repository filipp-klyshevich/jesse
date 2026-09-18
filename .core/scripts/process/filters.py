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


def find_any_duplicate(scraped_job, candidate_profile, database):
	print(f"Looking for possible duplicates of {scraped_job.title} by {scraped_job.publisher}")

	title_dup = find_any_dup_title(scraped_job, candidate_profile, database)

	if title_dup:
		return title_dup

	company_dup = find_any_dup_company(scraped_job, candidate_profile, database)

	return company_dup


# === Technical methods =====================================================================================


def find_any_dup_title(scraped_job, candidate_profile, database):
	# Selecting same company roles
	same_company_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_title",
		normalized_publisher=[scraped_job.normalized_publisher()]
	)

	if not same_company_rows:
		print(f"This is the first role from {scraped_job.publisher}, skipping duplicate detection")
		return None

	same_company_rows = collapse_internal_dupes(same_company_rows)
	exact_dup = try_exact_dupes(same_company_rows, scraped_job.normalized_title(), scraped_job.publisher)

	if exact_dup:
		return exact_dup

	sim_rows = try_fuzzy_comp(same_company_rows, 0.8, 1, scraped_job.title, scraped_job.publisher)

	if not sim_rows:
		return None

	return try_ai_comp(sim_rows, scraped_job.title, 1)


def find_any_dup_company(scraped_job, candidate_profile, database):
	# Selecting global roles with same name
	same_title_rows = database.select_recent_rows_where(
		candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS"),
		"job_id", "title", "publisher", "normalized_publisher",
		normalized_title=[scraped_job.normalized_title()]
	)

	if not same_title_rows:
		print(f"This is the first role called {scraped_job.title}, skipping duplicate detection")
		return None

	print_interruption("Role name dup, check it out!!!") # Temporary, will be removed

	same_title_rows = collapse_internal_dupes(same_title_rows)
	exact_dup = try_exact_dupes(same_title_rows, scraped_job.normalized_publisher(), scraped_job.title)
	
	if exact_dup:
		return exact_dup

	sim_rows = try_fuzzy_comp(same_title_rows, 0.8, 2, scraped_job.publisher, scraped_job.title, True)

	if not sim_rows:
		return None

	return try_ai_comp(sim_rows, scraped_job.publisher, 2, True)


def try_exact_dupes(selected_rows, comp_string, dup_owner):
	exact_dup = next(
		iter([row for row in selected_rows if row[3] == comp_string]),
	None)

	if exact_dup:
		print(f"Found an exact duplicate with {dup_owner}")
		return ScrapedJob(exact_dup[0], exact_dup[1], exact_dup[2], "")
	else:
		return None


def collapse_internal_dupes(selected_rows):
	selected_rows_uq = list({row[3]: row for row in selected_rows}.values())
	collapsed = len(selected_rows) - len(selected_rows_uq)

	if collapsed > 0:
		print(f"Collapsed {collapsed} internal duplicates")

	return selected_rows_uq


def try_fuzzy_comp(selected_rows, sim_threshold, comp_field, comp_string, dup_owner, short_str=False):
	sim_rows = []

	for row in selected_rows:
		score = (
			fuzz.WRatio(row[comp_field], comp_string) / 100.0
			if short_str
			else fuzz.token_set_ratio(row[comp_field], comp_string) / 100.0
		)

		if score > sim_threshold:
			sim_rows.append((row, score))

	if not sim_rows:
		print(f"No roles with {dup_owner} score similarity higher than {sim_threshold}")
		return None
	
	print(f"Found some potential dupes:")
	for row, score in sim_rows:
		print(f"{comp_string} --> {row[comp_field]} = {score:.2f}")

	return sim_rows


def try_ai_comp(sim_rows, comp_string, comp_field, of_publisher=False):
	ai_response = clankerlib.identify_dupes(comp_string, {row[comp_field] for row, _ in sim_rows}, of_publisher)
	ai_dupe = next(
		iter([row for row, _ in sim_rows if row[comp_field] == ai_response]),
	None)

	if ai_dupe:
		print(f"AI found a probable duplicate: {ai_response}")
		return ScrapedJob(ai_dupe[0], ai_dupe[1], ai_dupe[2], "")
	else:
		print(f"AI responded with {ai_response}, meaning no duplicates found")
		return None