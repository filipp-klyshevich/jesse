import json
from pathlib import Path

import json_repair

import ai.claude_client as claude
import ai.gemini_client as gemini
from ai.prompts import Prompts
from misc.job_mode_bm import decode_work_modes
from process.pdfmaster import is_overcapped, true_length



# ===== Gemini ============================================================================


def optimize_desc(job_desc, context):
	context.logger.ai("Optimizing job description...")

	prompt = (
		Prompts.new()
		.add_file_prompt("optimize_job_desc")
		.add_literal("Below is the job description:")
		.add_literal(job_desc)
		.build()
	)


	if not context.gemini_down:
		ai_response, req_id = gemini.request(prompt, context, "OPT_DESC", retries=2, retry_timer=3)
	else:
		ai_response, req_id = gemini.request(prompt, context, "OPT_DESC", retries=0)


	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		context.logger.interruption(f"AI failed to respond, skipping optimization")
		return job_desc


	if len(ai_response) >= len(job_desc):  # in case AI optimization has failed
		ai_response = job_desc

	context.logger.ai(f"AI optimized desc by {(1 - len(ai_response) / len(job_desc)):.1%}")
	return ai_response
		


# ===== Claude ============================================================================

def identify_dupes(new_string, existing_strings, of_publisher, context):
	context.logger.ai(f"Identifying dupes of {new_string}...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("identify_dupes_pub" if of_publisher else "identify_dupes")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal("The new name is:")
		.add_literal(new_string)
		.add_literal("Below is the list of existing names in my database:")
		.add_literal("\n".join(existing_strings))
		.build()
	)

	ai_response, req_id = claude.request_haiku(prompt, system_prompt, 30, context, "ID_DUPES")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		context.logger.interruption(f"AI failed to respond, defaulting to OK")
		return "OK"

	context.logger.ai(f"AI responded with {ai_response}")
	return ai_response
		


def en_masse_screening(job_previews, context):
	context.logger.ai(f"Screening {len(job_previews)} job titles en masse...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("en_masse_screening")
		.add_literal(context.candidate_profile.get_experience())
		.add_literal(context.candidate_profile.get_reqs())
		.add_literal(f"Below is the list of job titles:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal("\n".join([f"ID: {job.job_id}; TITLE: {job.title}" for job in job_previews]))
		.build()
	)

	ai_response, req_id = claude.request_sonnet(prompt, system_prompt, 1800, context, "EN_MASSE", should_think=True, effort="low")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response during en masse screening")

	json_list = json_repair.loads(ai_response)

	context.logger.ai(f"AI returned a list of {len(json_list)} screened titles")
	context.logger.write_log(ai_response)

	return json_list



def extract_meta_info(scraped_job, context):
	context.logger.ai("Identifying text language and work modes...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("extract_meta_info")
		.add_literal("Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(scraped_job.title)
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response, req_id = claude.request_haiku(prompt, system_prompt, 50, context, "EXTRACT_META")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response during meta info extraction")

	json_dict = json_repair.loads(ai_response)
	context.logger.ai(f"AI identified the language as {json_dict['LANG']} and work modes as {json_dict['WORK_MODES']}")

	return json_dict



def evaluate_offer(scraped_job, context):
	context.logger.ai("Final evaluation of the job...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("evaluate_offer")
		.add_literal(context.candidate_profile.get_reqs())
		.add_literal(context.candidate_profile.get_experience())
		.add_literal(f"Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(scraped_job.title)
		.add_literal(f"Office location: {scraped_job.location}")
		.add_literal(f"Work mode: {', '.join(decode_work_modes(scraped_job.modes)) or 'On-site'}")  # If unknown, assume on-site
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response, req_id = claude.request_sonnet(prompt, system_prompt, 800, context, "EVAL_OFFER", should_think=True)

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response during offer evaluation")

	json_dict = json_repair.loads(ai_response)
	context.logger.ai(f"AI responded with {json_dict['RESULT']}")

	return json_dict



def extract_keywords(scraped_job, context):
	context.logger.ai("Extracting keywords...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("extract_keywords")
		.add_literal(f"Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(f"{scraped_job.title} by {scraped_job.publisher}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response, req_id = claude.request_haiku(prompt, system_prompt, 200, context, "KEYWORDS")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response while extracting keywords")

	context.logger.ai(f"AI extracted keywords: {ai_response}")
	return ai_response



def generate_cv_args(scraped_job, keywords, entries, max_bullets_entry, recorder, context):
	context.logger.ai("Generating params for CV...")

	emb_mode = context.candidate_profile.get_static_data("EMBELLISHMENT-MODE")

	emb_title_rules = [
		"Keep past titles and project names unchanged.",
		"Keep past titles unchanged. Optimize project names for ATS.",
		"Always aggresively ATS-optimize past titles and project names, without implying higher seniority or scope."
	][emb_mode]

	emb_skill_rules = [
		"Only add skills explicitly mentioned in my profile or past jobs.",
		"Assume I have all required soft skills. Only add hard skills explicitly mentioned in my profile or past jobs.",
		"Assume I have all required soft and hard skills. Only add specific named software if mentioned in my profile or past jobs."

	][emb_mode]

	system_prompt = (
		Prompts.new()
		.add_file_prompt("generate_cv")
		.substitute("EMB-TITLE-RULES", emb_title_rules)
		.substitute("EMB-SKILL-RULES", emb_skill_rules)
		.add_literal(context.candidate_profile.get_experience())
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(f"Only use profile entries {str(entries)} and additional skills section; when generating bullets, do exactly {max_bullets_entry} per entry. Job description:")
		.add_literal(f"Title: {scraped_job.title}")
		.add_literal(f"Keywords: {keywords}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response, req_id = claude.request_sonnet(prompt, system_prompt, 1500, context, "GEN_CV")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response during CV generation")

	recorder.write_debug("cv_gen", ai_response)

	json_dict = json_repair.loads(ai_response)
	context.logger.ai(f"AI successfully generated a CV dictionary with {len(json_dict)} entries")

	return json_dict



def generate_cover_body(scraped_job, keywords, entries, recorder, context):
	context.logger.ai("Generating body for cover...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("generate_cover")
		.substitute("CANDIDATE-FULL-NAME", context.candidate_profile.get_static_data("CANDIDATE-FULL-NAME"))
		.add_literal(context.candidate_profile.get_experience())
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(f"Only use info from entries {str(entries)} in my profile. Role description:")
		.add_literal(f"{scraped_job.title} published by {scraped_job.publisher}")
		.add_literal(f"Keywords: {keywords}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response, req_id = claude.request_sonnet(prompt, system_prompt, 1000, context, "GEN_COVER")

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response during cover generation")

	recorder.write_debug("cover_gen", ai_response)

	context.logger.ai(f"AI successfully generated a cover body")
	return ai_response



def assert_text_length(text, max_length, context):
	if not isinstance(text, str) or not is_overcapped(text, max_length):
		return text

	text_tlength = true_length(text)

	context.logger.ai(f"Shortening text from {text_tlength} to under {max_length} symbols")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("shorten_text")
		.build()
	)

	results_list = [text]
	shorten_attempts = 0

	# Make requests 3 times or until it succeeds
	while shorten_attempts < 3:

		# Gradually increasing aggressiveness
		target_length = int(max_length * (1 - 0.05 * shorten_attempts))

		prompt = (
			Prompts.new()
			.add_literal(f"Shorten this text from {text_tlength} to below {target_length} symbols:")
			.add_literal(text)
			.build()
		)

		ai_response, req_id = claude.request_haiku(prompt, system_prompt, target_length // 3, context, "SHORTEN_TEXT")
		shorten_attempts += 1

		if ai_response:
			results_list.append(ai_response)
		else:
			if req_id is not None:
				context.database.invalidate_ai_request(req_id)

		if ai_response and not is_overcapped(ai_response, max_length):
			break # indicates success
	
	best_attempt = min(results_list, key=true_length)

	context.logger.ai(f"AI shortened the text from {text_tlength} to {true_length(best_attempt)} symbols, took {shorten_attempts} attempt(s)")

	return best_attempt



def broaden_query(old_query, context):
	context.logger.ai("Broadening search query...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("broaden_search_query")
		.add_literal(context.candidate_profile.get_reqs())
		.add_literal(context.candidate_profile.get_experience())
		.add_literal(f"Here's the current search query, broaden it:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(old_query)
		.build()
	)

	ai_response, req_id = claude.request_sonnet(prompt, system_prompt, 1000, context, "BROADEN_QUERY", should_think=True)

	if not ai_response:
		if req_id is not None:
			context.database.invalidate_ai_request(req_id)

		raise RuntimeError("AI returned an invalid response while trying to broaden query")

	context.logger.ai(f"AI generated a new query: {ai_response}")
	return ai_response