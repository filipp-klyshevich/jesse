from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import re

from colorama import Fore, Style
from google import genai

import clankerlib
import datagrabber
import pdfcomp
import soundboard


# ====================================================================================================
#  Main job processing logic
# ====================================================================================================


OUTPUT_PATH = Path(".OUTPUT")


def sanitize_file_name(text):
	text = "".join(c for c in text if c not in r'\/:*?%"<>|').strip() # remove prohibited symbols
	text = re.sub(r'\s+', ' ', text) # normalize whitespaces
	return text


def sanitize_latex_string(text):
	# Just in case
	if not isinstance(text, str):
		return text

	text = text.replace('\\n', '') # removes broken new lines, just in case
	text = text.replace('\\"', '"') # replaces broken quotes, just in case
	text = re.sub(r'\s*\\par\s*', r' \\par ', text) # surrounds \par with spaces
	text = re.sub(r'(?<!\\)([&%#])', r'\\\1', text) # escapes &%#
	text = re.sub(r'([{}])\1+', r'\1', text) # remove repeating {}
	
	return text


def get_formatted_date():
    now = datetime.now()
    day = now.day
    suffix = "th" if 10 < day % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{now:%B} {day}{suffix}, {now.year}"


# Protects against duplicates by checking the existing folders
def shouldAcceptJobName(company_folder_name):
    target_folder = OUTPUT_PATH / company_folder_name

    # If no same folder exists, accept
    if not target_folder.exists():
        return True, company_folder_name


    created_time = datetime.fromtimestamp(target_folder.stat().st_ctime)
    time_since_created = datetime.now() - created_time

    # If an old folder exists, try for a name with R at the end
    if time_since_created > timedelta(weeks=4):
        new_name = company_folder_name + (" " if not s.endswith((" ", "R")) else "") + "R"
        return shouldAcceptJobName(new_name)


    # Otherwise, reject a recent duplicate
    return False, company_folder_name



def process_role(role_name, publisher, role_desc, role_url):
	# Skip blacklisted companies
	candidate_static_data = datagrabber.candidate_static_data()
	blacklisted = candidate_static_data["FILTER-BLACKLIST"]

	if publisher in blacklisted:
		print(f"{Fore.RED}PUBLISHER {publisher} IS BLACKLISTED{Style.RESET_ALL}")
		return


	# Pre-generate folder name to check for duplicates
	company_folder_name = sanitize_file_name(f"{publisher} - {role_name}")
	nameAccepted, company_folder_name = shouldAcceptJobName(company_folder_name)

	if not nameAccepted:
		print(f"{Fore.RED}DUPLICATE POSTING WITH A NEW ID DETECTED{Style.RESET_ALL}")
		return


	# Optimizing desc to cut costs
	role_desc = f"Role: {role_name}\nPosted by: {publisher}\n\n{role_desc}"
	role_desc = clankerlib.optimize_desc(role_desc)


	# Performing language filter
	ai_response_lfilter = clankerlib.language_filter(role_desc)

	if ai_response_lfilter.upper() in {"EN", "ENG", "ENGLISH"}: # failsafe against wrong format
		print(f"POSTING LANGUAGE: {Fore.GREEN}EN{Style.RESET_ALL}")
	else:
		print(f"POSTING LANGUAGE: {Fore.RED}{ai_response_lfilter}{Style.RESET_ALL}")
		soundboard.whenBadJob()
		return


	# Performing main filter
	ai_response_mfilter = clankerlib.main_filter(role_desc)
	args_dictionary = json.loads(ai_response_mfilter)

	if args_dictionary.get("RESULT") == "OK":
		print(f"FILTER VERDICT: {Fore.GREEN}OK{Style.RESET_ALL}")
	else:
		print(f"FILTER VERDICT: {Fore.RED}{args_dictionary.get('RESULT')}{Style.RESET_ALL}, REASON: {Fore.RED}{args_dictionary.get('REASON')}{Style.RESET_ALL}")
		soundboard.whenBadJob()
		return

	soundboard.whenGoodJob()
	entries = args_dictionary.get('ENTRIES')


	# Setting up main and debug folders
	company_folder_path = OUTPUT_PATH / company_folder_name
	company_folder_path.mkdir(parents=True, exist_ok=False)

	debug_folder_path = company_folder_path / "debug"
	debug_folder_path.mkdir(parents=True, exist_ok=False)


	# Recording url and filter files
	(company_folder_path / "job_posting.url").write_text(f"[InternetShortcut]\nURL={role_url}")
	(debug_folder_path / "optimized_desc.txt").write_text(role_desc, encoding="utf-8")
	(debug_folder_path / "filter_results.log").write_text(f"LANGUAGE: {ai_response_lfilter}\n\n{ai_response_mfilter}", encoding="utf-8")


	# Separately handling non-school entries
	entries_no_edu = [entry for entry in entries if not entry.startswith("SCHOOL")]

	# Calculating amount of bullets
	sections_count = len({''.join(c for c in entry if not c.isdigit()) for entry in entries})
	free_space = 420 - 38 * sections_count - 40 * len(entries)
	total_extra_bullets = math.floor(free_space / 15.5)
	max_bullets_per_entry = math.ceil(total_extra_bullets / len(entries_no_edu)) + 1


	# Generating args dictionary for cv
	ai_response_cv = clankerlib.create_cv_contents(role_desc, entries_no_edu, max_bullets_per_entry)
	(debug_folder_path / "generated_cv_contents.log").write_text(ai_response_cv, encoding="utf-8")
	args_dictionary = json.loads(ai_response_cv)


	# Shortening args that are too long
	pattern = re.compile(r'L(\d+)$')

	for key, value in args_dictionary.items():
		match = pattern.search(key)

		if not match:
			continue

		max_length = int(match.group(1))
		
		if isinstance(value, list):
			args_dictionary[key] = [clankerlib.ensure_max_length(item, max_length, key) for item in value]
		else:
			args_dictionary[key] = clankerlib.ensure_max_length(value, max_length, key)


	# Mixing generated contents with static contents
	args_dictionary.update(datagrabber.candidate_static_data())


	# Sanitizing strings for Latex
	for key, value in args_dictionary.items():
		if isinstance(value, list):
			args_dictionary[key] = [sanitize_latex_string(item) for item in value]
		else:
			args_dictionary[key] = sanitize_latex_string(value)


	# Adding the remaining fields
	args_dictionary["CANDIDATE-NAME-FONT-SIZE"] = min(30, 45 - len(args_dictionary["CANDIDATE-FULL-NAME"]))

	for i in range(0, 5):
		args_dictionary[f"HARD-SKILL-L24-{i+1}"] = args_dictionary["HARD-SKILLS-L24"][i]
		args_dictionary[f"SOFT-SKILL-L24-{i+1}"] = args_dictionary["SOFT-SKILLS-L24"][i]


	# Compiling cv
	print("PREPARING TO COMPILE CV FILE")
	generated_sections = pdfcomp.build_sections(args_dictionary, entries, total_extra_bullets + len(entries))
	languages_section = pdfcomp.build_languages(args_dictionary)
	pdfcomp.compile_cv(args_dictionary, generated_sections, languages_section, company_folder_path)


	if args_dictionary["SHOULD-GENERATE-COVER"] == 0:
		return

	# Generating cover letter body
	ai_response_cover = clankerlib.create_cover_contents(role_desc, args_dictionary["COMPANY-NAME-L50"], entries)
	ai_response_cover = sanitize_latex_string(ai_response_cover)
	(debug_folder_path / "generated_cover_contents.log").write_text(ai_response_cover, encoding="utf-8")


	# Adding relevant fields to dictionary
	args_dictionary["COVER-LETTER-BODY-L1600"] = ai_response_cover
	args_dictionary["CURR-DATE"] = get_formatted_date()

	n_para = ai_response_cover.count("\\par")
	font_size = (18 - 0.002112 * len(ai_response_cover) - 0.76666 * n_para) / (1 - 0.04055 * n_para)
	font_size = min(11, round(font_size, 1))
	args_dictionary["COVER-LETTER-FONT-SIZE"] = font_size
	

	# Compiling cover
	print("PREPARING TO COMPILE COVER FILE")
	pdfcomp.compile_cover(args_dictionary, company_folder_path)