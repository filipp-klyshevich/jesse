import json
from pathlib import Path

import json_repair

import ai.claude_client as claude
import ai.gemini_client as gemini
from ai.prompts import Prompts
from process.pdfmaster import is_overcapped, true_length



# ===== Gemini ============================================================================

def identify_dupes(new_string, existing_strings, of_publisher, context):
	context.logger.ai(f"Identifying dupes of {new_string}...")

	prompt = (
		Prompts.new()
		.add_file_prompt("identify_dupes_pub" if of_publisher else "identify_dupes")
		.add_literal("The new name is:")
		.add_literal(new_string)
		.add_literal("Below is the list of existing names in my database:")
		.add_literal("\n".join(existing_strings))
		.build()
	)


	if not context.gemini_down:
		ai_response, crit_fail = gemini.request(prompt, context.logger)
	else:
		ai_response, crit_fail = gemini.request(prompt, context.logger, retries=1, retry_timer=3)

	context.gemini_down = crit_fail


	if ai_response:
		context.logger.ai(f"AI responded with {ai_response}")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, initiating fallback")
		return identify_dupes_fallback(new_string, existing_strings, of_publisher, context)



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
		ai_response, crit_fail = gemini.request(prompt, context.logger)
	else:
		ai_response, crit_fail = gemini.request(prompt, context.logger, retries=1, retry_timer=3)

	context.gemini_down = crit_fail


	if ai_response:
		optimization = 1 - len(ai_response) / len(job_desc)
		context.logger.ai(f"AI optimized desc by {optimization:.1%}")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, skipping optimization")
		return job_desc



# ===== Claude ============================================================================

def identify_dupes_fallback(new_string, existing_strings, of_publisher, context):
	context.logger.ai(f"Fallback: identifying dupes of {new_string}...")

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

	ai_response = claude.request_haiku(prompt, system_prompt, 30, context.logger)

	if ai_response:
		context.logger.ai(f"AI responded with {ai_response}")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, defaulting to OK")
		return "OK"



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

	ai_response = claude.request_sonnet(prompt, system_prompt, 1500, context.logger, should_think=True, effort="low")

	if ai_response:
		json_list = json_repair.loads(ai_response)

		context.logger.ai(f"AI returned a list of {len(json_list)} screened titles")
		context.logger.write_log(ai_response)

		return json_list
	else:
		context.logger.interruption("AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None



def identify_language(job_desc, context):
	context.logger.ai("Identifying job description language...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("identify_language")
		.add_literal("Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(job_desc)
		.build()
	)

	ai_response = claude.request_haiku(prompt, system_prompt, 10, context.logger)

	if ai_response:
		context.logger.ai(f"AI identified the language to be {ai_response}")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None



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
		.add_literal(f"Title: {scraped_job.title}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 600, context.logger, should_think=True)

	if ai_response:
		json_dict = json_repair.loads(ai_response)

		if json_dict["RESULT"] == "OK":
			context.logger.ai(f"AI responded with {json_dict['RESULT']}, and a list of entries: {', '.join(json_dict['ENTRIES'])}")
		else:
			context.logger.ai(f"AI responded with: {json_dict['RESULT']}")

		return json_dict
	else:
		context.logger.interruption(f"AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None



def generate_cv_args(scraped_job, entries, max_bullets_entry, recorder, context):
	context.logger.ai("Generating params for CV...")

	emb_mode = context.candidate_profile.get_static_data("EMBELLISHMENT-MODE")

	emb_title_rules = [
		"Keep past work and project titles as they are.",
		"You may ATS-optimize project names.",
		"You must aggresively ATS-optimize past work and project titles, without implying higher seniority or different scope."
	][emb_mode]

	emb_skill_rules = [
		"Only add skills mentioned in my profile.",
		"Assume I have all required soft skills.",
		"Assume I have all required skills. Do not assume niche programming or software expertise unless it's mentioned in my profile."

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
		.add_literal(f"Only use profile entries {str(entries)}; when generating bullets, do exactly {max_bullets_entry} per entry. Job description:")
		.add_literal(f"Title: {scraped_job.title}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 1500, context.logger)
	recorder.write_debug("cv_gen", ai_response)

	if ai_response:
		json_dict = json_repair.loads(ai_response)
		context.logger.ai(f"AI successfully generated a CV dictionary with {len(json_dict)} entries")

		return json_dict
	else:
		context.logger.interruption(f"AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None



def generate_cover_body(scraped_job, entries, recorder, context):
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
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 1000, context.logger)
	recorder.write_debug("cover_gen", ai_response)

	if ai_response:
		context.logger.ai(f"AI successfully generated a cover body")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None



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

		ai_response = claude.request_haiku(prompt, system_prompt, target_length // 3, context.logger)
		shorten_attempts += 1

		if ai_response:
			results_list.append(ai_response)

		if not is_overcapped(ai_response, max_length):
			break # indicates success
	
	best_attempt = min(results_list, key=len)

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

	ai_response = claude.request_sonnet(prompt, system_prompt, 700, context.logger, should_think=True)

	if ai_response:
		context.logger.ai(f"AI generated a new query: {ai_response}")
		return ai_response
	else:
		context.logger.interruption(f"AI failed to respond, investigation is required; stopping the session...")
		context.stop_event.set()

		return None