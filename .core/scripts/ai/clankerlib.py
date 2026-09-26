import json
from pathlib import Path

import json_repair

import ai.claude_client as claude
import ai.gemini_client as gemini
from ai.prompts import Prompts
from misc.colorcoder import print_ai, print_interruption


def identify_dupes(new_string, existing_strings, of_publisher):
	print_ai(f"Identifying dupes of {new_string}...")

	prompt = (
		Prompts.new()
		.add_file_prompt("identify_dupes_pub" if of_publisher else "identify_dupes")
		.add_literal("The new name is:")
		.add_literal(new_string)
		.add_literal("Below is the list of existing names in my database:")
		.add_literal("\n".join(existing_strings))
		.build()
	)

	ai_response = gemini.request(prompt, 5)

	if ai_response:
		print_ai(f"AI responded with {ai_response}")
		return ai_response
	else:
		print_ai(f"AI failed to complete request, returning OK")
		return "OK"


def en_masse_screening(job_previews, candidate_profile):
	print_ai(f"Screening {len(job_previews)} job titles en masse...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("en_masse_screening")
		.add_literal(candidate_profile.get_experience())
		.add_literal(candidate_profile.get_reqs())
		.add_literal(f"Below is the list of job titles:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal("\n".join([f"ID: {job.job_id}; TITLE: {job.title}" for job in job_previews]))
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 1500, should_think=True)
	json_list = json_repair.loads(ai_response)

	print_ai(f"AI returned a list of {len(json_list)} screened titles")
	print_ai(ai_response) # DEBUG

	return json_list


def optimize_desc(job_desc):
	print_ai("Optimizing job description...")

	prompt = (
		Prompts.new()
		.add_file_prompt("optimize_job_desc")
		.add_literal("Below is the job description:")
		.add_literal(job_desc)
		.build()
	)

	ai_response = gemini.request(prompt)

	if ai_response:
		optimization = 1 - len(ai_response) / len(job_desc)
		print_ai(f"AI optimized desc by {optimization:.1%}")
		return ai_response
	else:
		print_ai(f"AI failed to complete request, cancelling optimization")
		return job_desc


def identify_language(job_desc):
	print_ai("Identifying job description language...")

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

	ai_response = claude.request_haiku(prompt, system_prompt, 10)
	print_ai(f"AI identified the language to be {ai_response}")

	return ai_response


def evaluate_offer(scraped_job, candidate_profile):
	print_ai("Final evaluation of the job...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("evaluate_offer")
		.add_literal(candidate_profile.get_reqs())
		.add_literal(candidate_profile.get_experience())
		.add_literal(f"Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(f"Title: {scraped_job.title}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 500, should_think=True)
	json_dict = json_repair.loads(ai_response)

	if json_dict["RESULT"] == "OK":
		print_ai(f"AI responded with {json_dict['RESULT']}, and a list of entries: {', '.join(json_dict['ENTRIES'])}")
	else:
		print_ai(f"AI responded with: {json_dict['RESULT']}")

	return json_dict


def generate_cv(scraped_job, candidate_profile, entries, bullets_per_entry):
	print_ai("Generating params for CV...")

	emb_mode = candidate_profile.get_static_data("EMBELLISHMENT-MODE")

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
		.substitute("BULLETS-AMOUNT", str(bullets_per_entry))
		.substitute("EMB-TITLE-RULES", emb_title_rules)
		.substitute("EMB-SKILL-RULES", emb_skill_rules)
		.add_literal(candidate_profile.get_experience())
		.add_literal(f"Below is the job description:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(f"Title: {scraped_job.title}")
		.add_literal(scraped_job.desc)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 1200)
	json_dict = json_repair.loads(ai_response)

	print_ai(f"AI successfully returned a dictionary with {len(json_dict)} key-value pairs")

	return json_dict


def broaden_query(old_query, candidate_profile):
	print_ai("Broadening search query...")

	system_prompt = (
		Prompts.new()
		.add_file_prompt("broaden_search_query")
		.add_literal(candidate_profile.get_reqs())
		.add_literal(candidate_profile.get_experience())
		.add_literal(f"Here's the current search query, broaden it:")
		.build()
	)

	prompt = (
		Prompts.new()
		.add_literal(old_query)
		.build()
	)

	ai_response = claude.request_sonnet(prompt, system_prompt, 700, should_think=True)
	print_ai(f"AI generated a new query: {ai_response}")

	return ai_response





"""

SYSTEM_PROMPT_SHORTEN = (
	Prompts.new()
	.add_from_file("system_45_shorten")
	.build()
)

def true_length(text):
	return len(text) - text.count("\\highlight") * 12

def is_overcapped(text, max_length):
	length = true_length(text)
	return length > (max_length * 1.1) and (length - max_length) > 10


def ensure_max_length(text, max_length, key):
	# Just in case
	if not isinstance(text, str):
		return text

	# Do nothing if overcap is less than 10% or 10 symbols
	if not is_overcapped(text, max_length):
		return text


	results_list = [text]
	total_elapsed = 0
	shorten_attempts = 0

	# Try to shorten text, repeat 3 times or until it succeeds
	while shorten_attempts < 3:

		# Gradually increasing aggressiveness
		target_length = int(max_length * (1 - 0.05 * shorten_attempts))

		# Builidng the prompt
		shorten_prompt = (
			Prompts.new()
			.add_literal(f"Shorten this text from {true_length(text)} to below {target_length} symbols:")
			.add_literal(text)
			.build()
		)

		shortened_text, elapsed, *_ = send_claude_request(shorten_prompt, SYSTEM_PROMPT_SHORTEN, target_length // 3, "claude-haiku-4-5")

		# Recording attempt
		results_list.append(shortened_text)
		total_elapsed += elapsed.total_seconds()
		shorten_attempts += 1

		if not is_overcapped(shortened_text, max_length):
			break # indicates success
	

	best_attempt = min(results_list, key=len)

	print(f"CLAUDE SHORTENED THE TEXT FROM {true_length(text)} TO {true_length(best_attempt)} SYMBOLS, TOOK {shorten_attempts} ATTEMPT(S) AND {total_elapsed:.2f} SECONDS")

	return best_attempt



def create_cv_contents(role_desc, entries, bullets_per_entry):
	prompt = (
		Prompts.new()
		.add_literal(f"Generate cv contents for the role below. Only use entries {str(entries)}; when generating bullets, do exactly {str(bullets_per_entry)}. Role description:")
		.add_role_desc(role_desc)
		.build()
	)

	ai_response, elapsed, *_ = send_claude_request(prompt, SYSTEM_PROMPT_GEN_CV, 2000, "claude-sonnet-5")
	print(f"CLAUDE GENERATED CV CONTENTS, TOOK {elapsed.total_seconds():.2f} SECONDS")

	return sanitize_json(ai_response)



def create_cover_contents(role_desc, company_name, entries):
	prompt = (
		Prompts.new()
		.add_literal(f"Generate cover letter body for the role below. Company name: {company_name}. Only use info from entries {str(entries)} in my profile. Role description:")
		.add_role_desc(role_desc)
		.build()
	)

	ai_response, elapsed, *_ = send_claude_request(prompt, SYSTEM_PROMPT_GEN_COVER, 1000, "claude-sonnet-5")
	print(f"CLAUDE GENERATED COVER CONTENTS, TOOK {elapsed.total_seconds():.2f} SECONDS")

	return ai_response
"""