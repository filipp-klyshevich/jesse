import json
import os
import time
from datetime import datetime
from pathlib import Path

import anthropic
from colorama import Fore, Style
from google import genai
from google.genai.errors import ServerError

import datagrabber
from prompts import Prompts
import soundboard


# ====================================================================================================
#  Gemini is used to optimize descriptions
# ====================================================================================================


INDEX_FILE = Path("scripts/gemini_index.txt")
GEMINI_KEYS_AMOUNT = 3



def get_rotating_api_key():
    try:
        curr_index = int(INDEX_FILE.read_text().strip())
    except (FileNotFoundError, ValueError):
        curr_index = 0

    INDEX_FILE.write_text(str((curr_index + 1) % GEMINI_KEYS_AMOUNT))

    return os.getenv(f"GEMINI_API_KEY_{curr_index}")



def optimize_desc(role_desc):
	start_time = datetime.now()
	initial_size = len(role_desc)
	retry_count = 0

	optimization_prompt = (
		Prompts.new()
		.add_from_file("optimize_desc")
		.add_role_desc(role_desc)
		.build()
	)


	# Trying until it fails 3 times
	while retry_count < 3:
		try:
			gemini_client = genai.Client(api_key=get_rotating_api_key())
			ai_response = gemini_client.models.generate_content(
				model="gemini-3.1-flash-lite",
				contents=optimization_prompt
			)

			role_desc = ai_response.text
			break  # Indicates success

		except Exception as e:
			print(f"GEMINI OPTIMIZATION FAILED WITH {Fore.RED}{type(e).__name__}{Style.RESET_ALL}, RETRYING IN 5 SECONDS...")
			soundboard.whenClankerFails()

			time.sleep(5)
			retry_count += 1


	elapsed = datetime.now() - start_time
	optimized = 1 - len(role_desc) / initial_size
	print(f"GEMINI OPTIMIZED TEXT BY {optimized:.1%}, TOOK {elapsed.total_seconds():.2f} SECONDS")

	return role_desc


# ====================================================================================================
#  Generic Claude methods used throughout the code
# ====================================================================================================


def sanitize_json(text):
	start = text.find('{')
	end = text.rfind('}')

	if start == -1 or end == -1 or start > end:
		print(f"JSON SANITIZATION {Fore.RED}FAILED{Style.RESET_ALL}; start = {start}, end = {end}")
		return ""

	return text[start:end + 1]


def send_claude_request(prompt, system_prompt, max_tokens, model, should_think=False, effort="medium"):
	start_time = datetime.now()
	retry_timer = 5

	# Trying until it responds
	while True:
		try:
			client = anthropic.Anthropic()

			request_params = {
				"model": model,
				"max_tokens": max_tokens,
				"system": [
					{
						"type": "text",
						"text": system_prompt,
						"cache_control": {
							"type": "ephemeral"
						}
					}
				],
				"messages": [
					{
						"role": "user",
						"content": prompt,
					}
				]
			}

			if should_think:
				if "haiku" in model.lower():
					request_params["thinking"] = {
						"type": "enabled",
						"budget_tokens": max(1024, max_tokens // 2) # not very practical, but 1024 is a hard minimum
					}
				else:
					request_params["thinking"] = {
						"type": "adaptive",
						"display": "summarized"
					}
					request_params["output_config"] = {
						"effort": effort
					}
			elif "haiku" not in model.lower():
				request_params["thinking"] = {
					"type": "disabled"
				}

			ai_response = client.messages.create(**request_params)

			break  # Indicates success

		except Exception as e:
			print(f"CLAUDE {model} FAILED WITH {Fore.RED}{type(e).__name__}{Style.RESET_ALL}, RETRYING IN {retry_timer} SECONDS...")
			soundboard.whenClankerFails()

			time.sleep(retry_timer)
			retry_timer *= 2


	elapsed = datetime.now() - start_time


	# Putting together the response
	full_response = "".join(block.text for block in ai_response.content if block.type == "text")
	full_response = full_response.strip().strip("`").strip()

	# Processing thinking data
	thinking_tokens = ai_response.usage.output_tokens_details.thinking_tokens if should_think else 0
	ai_thoughts = "\n".join(block.thinking for block in ai_response.content if block.type == "thinking").strip()
	
	if ai_thoughts:
		print(f"{Fore.CYAN}{ai_thoughts}{Style.RESET_ALL}")


	return full_response, elapsed, thinking_tokens


# ====================================================================================================
#  Claude Haiku 4.5 is used to: perform language filtering, shorten texts
# ====================================================================================================


SYSTEM_PROMPT_LANGUAGE_FILTER = (
	Prompts.new()
	.add_from_file("system_45_language_filter")
	.build()
)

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



def language_filter(role_desc):
	prompt = (
		Prompts.new()
		.add_role_desc(role_desc)
		.build()
	)

	ai_response, elapsed, *_ = send_claude_request(prompt, SYSTEM_PROMPT_LANGUAGE_FILTER, 20, "claude-haiku-4-5")
	print(f"CLAUDE IDENTIFIED THE LANGUAGE, TOOK {elapsed.total_seconds():.2f} SECONDS")

	return ai_response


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


# ====================================================================================================
#  Claude Sonnet 5 is used to: filter roles, create JSONs
# ====================================================================================================


EMBELLISHMENT_MODE = datagrabber.candidate_static_data()["EMBELLISHMENT-MODE"]

EMBELLISHMENT_TITLES = [
	"Do not change past work and project titles.",
	"You may ATS-optimize project names.",
	"Always ATS-optimize past work and project titles, without implying higher seniority. Never change organization names."
]

EMBELLISHMENT_SKILLS = [
	"Only add skills if my profile has them.",
	"Assume that I have all required skills not in my profile, except for programming languages and niche software.",
	"Assume that I have all required skills."

]

SYSTEM_PROMPT_MAIN_FILTER = (
	Prompts.new()
	.add_from_file("system_46_main_filter")
	.add_candidate_exp()
	.build()
	.replace("DYNAMIC-REQS", datagrabber.candidate_reqs() + "\n")
)

SYSTEM_PROMPT_GEN_CV = (
	Prompts.new()
	.add_from_file("system_46_gen_cv")
	.add_candidate_exp()
	.build()
	.replace("EMBELLISHMENT-MODE-TITLES", EMBELLISHMENT_TITLES[EMBELLISHMENT_MODE])
	.replace("EMBELLISHMENT-MODE-SKILLS", EMBELLISHMENT_SKILLS[EMBELLISHMENT_MODE])
)

SYSTEM_PROMPT_GEN_COVER = (
	Prompts.new()
	.add_from_file("system_46_gen_cover")
	.add_candidate_exp()
	.build()
	.replace("CANDIDATE-FULL-NAME", datagrabber.candidate_static_data()["CANDIDATE-FULL-NAME"])
)

SYSTEM_PROMPT_BROADEN_QUERY = (
	Prompts.new()
	.add_from_file("system_46_broaden_query")
	.add_candidate_exp()
	.add_literal("\n" + "Job requirements:")
	.add_literal(datagrabber.candidate_reqs())
	.build()
)



def main_filter(role_desc):
	prompt = (
		Prompts.new()
		.add_role_desc(role_desc)
		.build()
	)

	ai_response, elapsed, ttokens = send_claude_request(prompt, SYSTEM_PROMPT_MAIN_FILTER, 800, "claude-sonnet-5", True)
	print(f"CLAUDE FILTERED THE JOB, TOOK {elapsed.total_seconds():.2f} SECONDS, USED {ttokens} THINKING TOKENS")

	return sanitize_json(ai_response)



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



def broaden_query(current_query):
	prompt = (
		Prompts.new()
		.add_literal(f"Here's the current search query, broaden it:")
		.add_role_desc(current_query)
		.build()
	)

	ai_response, elapsed, ttokens = send_claude_request(prompt, SYSTEM_PROMPT_BROADEN_QUERY, 1000, "claude-sonnet-5", True)
	print(f"CLAUDE BROADENED SEARCH QUERY, TOOK {elapsed.total_seconds():.2f} SECONDS, USED {ttokens} THINKING TOKENS")
	print(f"NEW QUERY: {ai_response}")

	return ai_response