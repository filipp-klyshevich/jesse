import json
from datetime import datetime
from pathlib import Path
import re
import time

from google import genai

import clankerlib
import pdfcomp
from prompts import Prompts
import soundboard


# ====================================================================================================
#  Main processing logic
# ====================================================================================================


def sanitize_file_name(text):
	return "".join(c for c in text if c not in r'\/:*?"<>|').strip()

def get_formatted_date():
    now = datetime.now()
    day = now.day
    suffix = "th" if 10 < day % 100 < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{now:%B} {day}{suffix}, {now.year}"


OUTPUT_PATH = Path(".OUTPUT")


def process_role(role, publisher, role_desc, role_url):
	# Filtering out bad job postings

	job_filter_prompt = (
		Prompts.new()
		.add_from_file("job_filter_intro")
		.add_reqs()
		.add_profile()
		.add_role_desc(role_desc)
		.add_from_file("job_filter_outro")
		.build()
	)

	ai_response = clankerlib.process_minor_request(job_filter_prompt)
	args_dictionary = json.loads(ai_response)
	print(f"AI VERDICT: {args_dictionary.get('RESULT')}, REASON: {args_dictionary.get('JUSTIFY')}")

	if args_dictionary.get("RESULT") != "OK":
		soundboard.whenBadJob()
		time.sleep(0.5)
		return;

	soundboard.whenGoodJob()


	# Job is ok

	print("CREATING A NEW FOLDER")
	company_folder_name = sanitize_file_name(f"{publisher} - {role}")
	company_folder_path = OUTPUT_PATH / company_folder_name

	# Add date if folder already exists
	if company_folder_path.exists():
		print("ROLE FOLDER EXISTS, ADDING DATE")
		company_folder_name += f" {datetime.now():%Y-%m-%d}"
		company_folder_path = OUTPUT_PATH / company_folder_name
		
	# Guess what
	company_folder_path.mkdir(parents=True, exist_ok=False)


	# Populating company folder with files

	print("CREATING URL AND DESC FILES")

	# Job url shortcut
	url_file_path = company_folder_path / "job_posting.url"
	url_file_path.write_text(f"[InternetShortcut]\nURL={role_url}")

	# Desc header for consistency
	role_desc = f"Role: {role}\nPosted by: {publisher}\n\n{role_desc}"

	# Job desc
	desc_file_path = company_folder_path / "job_description.txt"
	desc_file_path.write_text(role_desc, encoding="utf-8")


	# Generating cv and cover

	cv_prompt = (
		Prompts.new()
		.add_from_file("cv_instructions")
		.add_profile()
		.add_role_desc(role_desc)
		.build()
	)

	ai_response = clankerlib.process_major_request(cv_prompt)

	# Logging the response for debug
	response_log_path = company_folder_path / "ai_response.txt"
	response_log_path.write_text(ai_response, encoding="utf-8")

	# Sanitizing arguments
	ai_response = ai_response.replace("\\\\", "\\") # removes double \ for consistency
	ai_response = ai_response.replace('\\n', '') # removes broken new lines
	ai_response = re.sub(r'\s*\\par\s*', r' \\par ', ai_response) # surrounds \par with spaces
	ai_response = re.sub(r'(?<!\\\\)&', r'\\&', ai_response) # turns & into \&
	ai_response = re.sub(r'(?<!\\\\)%', r'\\%', ai_response) # turns % into \%
	ai_response = re.sub(r'(?<!\\)\\(?!\\)', r'\\\\', ai_response) # turns \ into \\ because compiler wants so

	# Additional fields
	args_dictionary = json.loads(ai_response)
	args_dictionary["CURR-DATE-L14"] = get_formatted_date()

	print("READY TO COMPILE PDF FILES")
	pdfcomp.compile_pdf("Filipp Klyshevich CV", company_folder_path, "cv_template", args_dictionary)
	pdfcomp.compile_pdf("Filipp Klyshevich cover", company_folder_path, "cover_template", args_dictionary)