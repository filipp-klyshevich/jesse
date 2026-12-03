from rapidfuzz import fuzz

import ai.clankerlib as clankerlib
from data.sql_select import SqlSelect
from misc.scraped_job import ScrapedJob


def remove_seen_ids(job_ids, context):
	selected_rows = (context.database.build_select()
		.from_table("jobs")
		.fields("external_id")
		.curr_user_id_at("user_id")
		.where_field_is("website", context.scraper.get_website_name())
		.where_field_one_of("external_id", job_ids)
		.run())

	seen_ids = [row[0] for row in selected_rows]
	remaining = [j for j in job_ids if j not in seen_ids]
	filtered_out = [j for j in job_ids if j in seen_ids]

	if not remaining:
		context.logger.failure("No new jobs present on the page")
	else:
		context.logger.success(f"Filtered out {len(filtered_out)} seen ids, {len(remaining)} remaining")

	return remaining, filtered_out



def is_blacklisted(scraped_job, context):
	blacklisted = context.candidate_profile.get_static_data("FILTER-BLACKLIST")
	is_bl = scraped_job.publisher in blacklisted or scraped_job.normalized_publisher() in blacklisted

	if is_bl:
		context.logger.failure(f"Publisher {scraped_job.publisher} is blacklisted")
	else:
		context.logger.success(f"Publisher is not blacklisted")

	return is_bl



def find_any_duplicate(job, ongoing_batch, context):
	context.logger.plain(f"Looking for possible duplicates of {job.title} by {job.publisher}")

	dup_period = context.candidate_profile.get_static_data("FILTER-DUP-WATCHLIST-DAYS")

	# Selecting same company roles
	same_company_rows = (context.database.build_select()
		.from_table("jobs")
		.fields("external_id", "website", "title", "publisher", "normalized_title")
		.curr_user_id_at("user_id")
		.where_field_is("normalized_publisher", job.normalized_publisher())
		.from_last_n_days("discovery_timestamp", dup_period)
		.prohibit_combination(verdict="DUPLICATE", verdict_data=f"{job.website}:{job.job_id}")
		.run())

	# Adding completed jobs from the current batch
	same_company_rows_batch = [
		(*bjob.pack_tuple(4), bjob.normalized_title()) for bjob in ongoing_batch
		if bjob.normalized_publisher() == job.normalized_publisher()
	]

	if same_company_rows_batch:
		context.logger.plain(f"Inserting {len(same_company_rows_batch)} extra rows from the current batch")
		same_company_rows.extend(same_company_rows_batch)

	title_dup = __find_dupes_by_field(same_company_rows, job.title, job.normalized_title(), 2, job.publisher, False, context)

	if title_dup:
		return title_dup

	# Selecting global roles with same name
	same_title_rows = (context.database.build_select()
		.from_table("jobs")
		.fields("external_id", "website", "title", "publisher", "normalized_publisher")
		.curr_user_id_at("user_id")
		.where_field_is("normalized_title", job.normalized_title())
		.from_last_n_days("discovery_timestamp", dup_period)
		.prohibit_combination(verdict="DUPLICATE", verdict_data=f"{job.website}:{job.job_id}")
		.run())

	# Adding completed jobs from the current batch
	same_title_rows_batch = [
		(*bjob.pack_tuple(4), bjob.normalized_publisher()) for bjob in ongoing_batch
		if bjob.normalized_title() == job.normalized_title()
	]

	if same_title_rows_batch:
		context.logger.plain(f"Inserting {len(same_title_rows_batch)} extra rows from the current batch")
		same_title_rows.extend(same_title_rows_batch)

	return __find_dupes_by_field(same_title_rows, job.publisher, job.normalized_publisher(), 3, job.title, True, context)



def __find_dupes_by_field(selected_rows, target_str, target_str_normal, target_field, dup_owner, of_publisher, context):
	conn1 = "titled" if of_publisher else "from"
	conn2 = "from" if of_publisher else "titled"

	# Preliminary check
	if not selected_rows:
		context.logger.success(f"Duplicate filter passed: this is the first role {conn1} {dup_owner}")
		return None


	# Collapse identical rows, assuming #3 is the normalized target field
	selected_rows_uq = list({row[4]: row for row in selected_rows}.values())
	context.logger.plain(f"Collapsed {len(selected_rows) - len(selected_rows_uq)} internal duplicates")


	# Exact duplicate check
	exact_dup = next((row for row in selected_rows_uq if row[4] == target_str_normal), None)

	if exact_dup:
		context.logger.failure(f"Duplicate filter failed with an exact match {conn2} {exact_dup[target_field]}")
		return ScrapedJob(*exact_dup[:4], "link unused")

	
	# Fuzzy string comp
	ratio_func = fuzz.WRatio if of_publisher else fuzz.token_set_ratio
	sim_threshold = 0.8
	sim_rows = []

	for row in selected_rows_uq:
		score = ratio_func(row[target_field], target_str) / 100.0
		if score > sim_threshold:
			sim_rows.append((row, score))

	if not sim_rows:
		context.logger.success(f"Duplicate filter passed: no roles {conn1} {dup_owner} score sim higher than {sim_threshold}")
		return None


	# Leave the 50 highest scorers
	sim_rows = sorted(sim_rows, key=lambda x: x[1], reverse=True)[:50]

	context.logger.plain(f"Found some potential dupes:")
	for row, score in sim_rows[:20]:
		context.logger.plain(f"{target_str} --> {row[target_field]} = {score:.2f}")

	if len(sim_rows) > 20:
		context.logger.plain(f"...and {len(sim_rows) - 20} more entries")


	# Finally, AI makes a decision
	ai_response = clankerlib.identify_dupes(target_str, {row[target_field] for row, _ in sim_rows}, of_publisher, context)
	ai_dupe = next((row for row, _ in sim_rows if row[target_field] == ai_response), None)

	if ai_dupe:
		context.logger.failure(f"Duplicate filter failed, AI found a match: {ai_response}")
		return ScrapedJob(*ai_dupe[:4], "link unused")
	else:
		context.logger.plain(f"AI found no duplicates")

	context.logger.success(f"Duplicate filter passed")
	return None



def en_masse_ai_screening(job_previews, context):
	if len(job_previews) <= 3:
		context.logger.failure(f"Too little jobs for an effective AI screening, skipping...")
		return job_previews, []

	ai_response_list = clankerlib.en_masse_screening(job_previews, context)

	remaining = []
	filtered_out = []

	for entry in ai_response_list:
		original_job = (
			next((job for job in job_previews if entry["ID"] == job.job_id), None)
			or next((job for job in job_previews if entry["TITLE"] == job.title), None)
		)

		if not original_job:
			context.logger.interruption(f"Job titled {entry['TITLE']} ({entry['ID']}) from screening results couldn't be matched")
			continue

		if entry["RESULT"] not in ["OK", "INVALID_LOC", "REJECT"]:
			context.logger.interruption(f"Unexpected screening result: {entry['RESULT']} for job {entry['TITLE']} ({entry['ID']})")
			continue

		if entry["RESULT"] == "OK":
			remaining.append(original_job)
		else:
			filtered_out.append((original_job, entry["RESULT"], entry["REASON"]))


	# Failsafe: adding back jobs that are missing from the AI output
	rejected_jobs = [job for job, _, _ in filtered_out]
	remaining.extend(
		missing for missing in job_previews
		if missing not in remaining and missing not in rejected_jobs
	)

	if not remaining:
		context.logger.failure("All jobs were filtered out by AI screening")
	else:
		context.logger.success(f"Filtered out {len(filtered_out)} jobs with AI screening, {len(remaining)} remaining")

	return remaining, filtered_out



def is_valid_lang(lang_code, context):
	is_en = lang_code.upper() in {"EN", "ENG", "ENGLISH"} # failsafe

	if is_en:
		context.logger.success(f"Job description is in English")
	else:
		context.logger.failure(f"Job description is not in English")

	return is_en



def evaluate_offer(scraped_job, context):
	ai_response_dict = clankerlib.evaluate_offer(scraped_job, context)

	if ai_response_dict["RESULT"] not in ["OK", "INVALID_LOC", "REJECT"]:
		context.logger.interruption(f"Unexpected evaluation result: {ai_response_dict['RESULT']} for job {scraped_job.title}")
		return None, None, None

	if ai_response_dict["RESULT"] == "OK":
		context.logger.success("Final filter passed, this job is suitable for the candidate")
	else:
		context.logger.failure(f"Job was rejected by AI, reason: {ai_response_dict['REASON']}")

	return ai_response_dict["RESULT"], ai_response_dict["REASON"], ai_response_dict["ENTRIES"]