from rapidfuzz import fuzz

import ai.clankerlib as clankerlib
from containers.scraped_job import ScrapedJob
from data.sql_select import SqlSelect
from misc.colorcoder import print_interruption, print_success, print_failure


def remove_seen_ids(job_ids, website, database):
	selected_rows = database.run_select(
		SqlSelect.from_table("jobs")
		.fields("job_id")
		.where_field_is("website", website)
		.where_field_one_of("job_id", job_ids)
		.get()
	)

	seen_ids = [row[0] for row in selected_rows]
	remaining = [j for j in job_ids if j not in seen_ids]
	filtered_out = [j for j in job_ids if j in seen_ids]

	if not remaining:
		print_failure("No new jobs present on the page")
	else:
		print_success(f"Filtered out {len(filtered_out)} seen ids, {len(remaining)} remaining")

	return remaining, filtered_out


def is_blacklisted(scraped_job, candidate_profile):
	blacklisted = candidate_profile.get_static_data("FILTER-BLACKLIST")
	is_bl = scraped_job.publisher in blacklisted or scraped_job.normalized_publisher() in blacklisted

	if is_bl:
		print_failure(f"Publisher {job_preview.publisher} is blacklisted")
	else:
		print_success(f"Published is not blacklisted")

	return is_bl


def find_any_duplicate(job, ongoing_batch, website, candidate_profile, database):
	print(f"Looking for possible duplicates of {job.title} by {job.publisher}")

	dup_period = candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS")

	# Selecting same company roles
	same_company_rows = database.run_select(
		SqlSelect.from_table("jobs")
		.fields("job_id", "title", "publisher", "normalized_title")
		.where_field_is("normalized_publisher", job.normalized_publisher())
		.from_last_n_days("discovered_at", dup_period)
		.prohibit_combination(verdict="DUPLICATE", verdict_data=f"{website}:{job.job_id}")
		.get()
	)

	# Adding prefiltered jobs from the ongoing batch
	same_company_rows.extend(
		(bjob.job_id, bjob.title, bjob.publisher, bjob.normalized_title()) for bjob in ongoing_batch
		if bjob.normalized_publisher() == job.normalized_publisher()
	)

	title_dup = __find_dupes_by_field(same_company_rows, job.title, job.normalized_title(), 1, job.publisher, False)

	if title_dup:
		return title_dup

	# Selecting global roles with same name
	same_title_rows = database.run_select(
		SqlSelect.from_table("jobs")
		.fields("job_id", "title", "publisher", "normalized_publisher")
		.where_field_is("normalized_title", job.normalized_title())
		.from_last_n_days("discovered_at", dup_period)
		.prohibit_combination(verdict="DUPLICATE", verdict_data=f"{website}:{job.job_id}")
		.get()
	)

	# Adding prefiltered jobs from the ongoing batch
	same_title_rows.extend(
		(bjob.job_id, bjob.title, bjob.publisher, bjob.normalized_publisher()) for bjob in ongoing_batch
		if bjob.normalized_title() == job.normalized_title()
	)

	return __find_dupes_by_field(same_title_rows, job.publisher, job.normalized_publisher(), 2, job.title, True)


def __find_dupes_by_field(selected_rows, target_str, target_str_normal, target_field, dup_owner, of_publisher):
	conn = "titled" if of_publisher else "from"

	# Preliminary check
	if not selected_rows:
		print_success(f"Duplicate filter passed: this is the first role {conn} {dup_owner}")
		return None

	# Collapse identical rows, assuming #3 is the normalized target field
	selected_rows_uq = list({row[3]: row for row in selected_rows}.values())
	print(f"Collapsed {len(selected_rows) - len(selected_rows_uq)} internal duplicates")

	# Exact duplicate check
	exact_dup = next((row for row in selected_rows if row[3] == target_str_normal), None)

	if exact_dup:
		print_failure(f"Duplicate filter failed with an exact match {conn} {dup_owner}")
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
		print_success(f"Duplicate filter passed: no roles {conn} {dup_owner} score sim higher than {sim_threshold}")
		return None
	
	print(f"Found some potential dupes:")
	for row, score in sim_rows:
		print(f"{target_str} --> {row[target_field]} = {score:.2f}")

	# Finally, AI makes a decision
	ai_response = clankerlib.identify_dupes(target_str, {row[target_field] for row, _ in sim_rows}, of_publisher)
	ai_dupe = next((row for row, _ in sim_rows if row[target_field] == ai_response), None)

	if ai_dupe:
		print_failure(f"Duplicate filter failed, AI found a match: {ai_response}")
		return ScrapedJob(*ai_dupe[:3], "")
	else:
		print(f"AI found no duplicates")

	print_success(f"Duplicate filter passed")
	return None


def en_masse_ai_screening(job_previews, candidate_profile):
	print(f"Now AI-screening {len(job_previews)} job titles")
	ai_response_list = clankerlib.en_masse_screening(job_previews, candidate_profile)

	remaining = []
	filtered_out_dict = {}

	for entry in ai_response_list:
		original_job = (
			next((job for job in job_previews if entry["ID"] == job.job_id), None)
			or next((job for job in job_previews if entry["TITLE"] == job.title), None)
		)

		if not original_job:
			print_interruption(f"Job with title {entry['TITLE']} ({entry['ID']}) from screening results couldn't be matched")
			continue

		if entry["RESULT"] == "OK":
			remaining.append(original_job)
		else:
			filtered_out[original_job] = entry["RESULT"]

	remaining.extend(
		missing for missing in job_previews
		if missing not in remaining and missing not in filtered_out_dict
	)

	if not remaining:
		print_failure("All jobs were filtered out by AI screening")
	else:
		print_success(f"Filtered out {len(filtered_out_dict)} jobs with AI screening, {len(remaining)} remaining")

	return remaining, filtered_out_dict