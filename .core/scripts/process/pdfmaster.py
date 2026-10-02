import math
from pathlib import Path
import re
import shutil
import subprocess
from textwrap import dedent

from misc.colorcoder import print_success, print_interruption


SECTION_TITLES = {
	"JOB": "WORK HISTORY",
	"PROJECT": "PROJECTS",
	"SCHOOL": "EDUCATION",
	"VOLUNTEER": "VOLUNTEERING"
}

ASSETS_DIR = Path(".core/assets")

CV_TEMPLATE = ASSETS_DIR / "cv_template.tex"
COVER_TEMPLATE = ASSETS_DIR / "cover_template.tex"



def bullets_per_dynamic_entry(all_entries, dynamic_entries):
	sections_amount = len({''.join(c for c in entry if not c.isdigit()) for entry in all_entries})
	extra_space = 420 - 38 * sections_amount - 40 * len(all_entries)
	total_dbullets = math.floor(extra_space / 15.5) + len(dynamic_entries)
	max_dbullets_entry = math.ceil(total_dbullets / len(dynamic_entries))

	return max_dbullets_entry, total_dbullets



def true_length(text):
	return len(text) - text.count("\\highlight") * 12



def is_overcapped(text, max_length):
	length = true_length(text)
	return length > (max_length * 1.1) and (length - max_length) > 10



def sanitize_latex_text(text):
	if not isinstance(text, str):
		return text

	text = text.replace('\\n', '') # removes broken new lines
	text = text.replace('\\"', '"') # replaces broken quotes
	text = re.sub(r'\s*\\par\s*', r' \\par ', text) # surrounds \par with spaces
	text = re.sub(r'(?<!\\)([&%#])', r'\\\1', text) # escapes &%#
	text = re.sub(r'([{}])\1+', r'\1', text) # remove repeating {}
	
	return text



def build_sections(cv_args, entries, total_dbullets):
	# Sort the entries in this order: JOB, PROJECT, SCHOOL, VOLUNTEER
	entries.sort(key=lambda x: (
		re.match(r'[A-Z]+', x).group(),
		int(re.search(r'\d+', x).group())
	))


	# Add extra bullets if summary happens to be short
	summary_length = true_length(cv_args["PROFESSIONAL-SUMMARY-L400"])
	total_dbullets += (summary_length < 440) + (summary_length < 320)


	# Calculating number of bullets for each entry
	entries_count = len(entries)
	bullets_count_list = [1] * entries_count
	remaining_dbullets = total_dbullets

	while remaining_dbullets > 0:
		for i in range(min(entries_count, remaining_dbullets)):
			if "SCHOOL" in entries[i]:
				continue

			bullets_count_list[i] += 1
			remaining_dbullets -= 1


	# Start building sections
	result = ""
	prev_section = ""

	for i in range(entries_count):
		entry = entries[i]
		curr_section = ''.join(c for c in entry if not c.isdigit())

		# Entries are sorted, so new entry type = new section
		if curr_section != prev_section:
			section_title = SECTION_TITLES[curr_section]
			result += f"""\\section*{{{section_title}}}

			"""

		# Start of a new entry
		entry_title = cv_args[f"{entry}-TITLE-L50"]
		entry_dates = cv_args[f"{entry}-DATES-L18"]

		result += f"""\\entry
		{{{entry_title}}}
		{{{entry_dates}}}
		{{
		"""

		# Filling out bullets
		entry_lines = cv_args[f"{entry}-BULLETS-L110"]
		
		for j in range(min(bullets_count_list[i], len(entry_lines))):
			result += f"""\\item {entry_lines[j]}
			"""

		# Entry complete
		result += """}

		"""

		prev_section = curr_section


	return dedent(result)



def build_languages(cv_args):
	languages = cv_args["CANDIDATE-LANGUAGES"]
	result = ""

	for language in languages:
		result += f"""\\item {language}
		"""

	return result



def compile_cv(cv_args, entries, total_dbullets, company_folder, aux_folder):
	print("Pre-generating sections for CV tex")

	# Pre-generating some sections
	generated_sections = build_sections(cv_args, entries, total_dbullets)
	languages_section = build_languages(cv_args)

	print("Building CV tex template")

	# Loading and building the tex template
	plain_template = CV_TEMPLATE.read_text(encoding="utf-8")
	plain_template = plain_template.replace("GENERATED-SECTIONS", generated_sections)
	plain_template = plain_template.replace("GENERATED-LANGUAGES", languages_section)

	# Subbing the rest of the args
	for key, value in cv_args.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))

	cand_name = cv_args['CANDIDATE-FULL-NAME']
	compile_pdf(f"{cand_name} CV", company_folder, aux_folder, plain_template)



'''def compile_cover(pdf_args, company_folder_path):
	# Loading cover template
	plain_template = COVER_TEMPLATE.read_text(encoding="utf-8")

	# Subbing keys
	for key, value in args_dictionary.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	compile_pdf(f"{datagrabber.candidate_static_data()['CANDIDATE-FULL-NAME']} cover", company_folder_path, plain_template)'''



def compile_pdf(file_name, target_folder, aux_folder, plain_tex):
	print(f"Setting up folders for {file_name}")

	# Ensuring needed paths exist
	target_folder.mkdir(exist_ok=True)
	aux_folder.mkdir(exist_ok=True)
	debug_folder = target_folder / "debug"
	debug_folder.mkdir(exist_ok=True)

	# Generating the tex files
	output_tex_file = target_folder / (file_name + ".tex")
	output_tex_file.write_text(plain_tex, encoding="utf-8")

	print(f"Now compiling {file_name}...")

	comp_result = subprocess.run(
		args=[
			"latexmk",
			"-xelatex",
			"-interaction=nonstopmode",
			"--aux-directory=" + str(aux_folder),
			"-output-directory=" + str(target_folder),
			str(output_tex_file)
		],
		stdout=subprocess.PIPE,
		stderr=subprocess.PIPE
	)

	if (target_folder / (file_name + ".pdf")).exists():
		print_success(f"File {file_name} compliled successfully")
	else:
		print_interruption(f"File {file_name} compilation failed")

		comp_error_file = debug_folder / f"{file_name} comp error.log"
		comp_error_file.write_text(f"STDOUT:\n{comp_result.stdout}\n\nSTDERR:\n{comp_result.stderr}", encoding="utf-8")

	# Hiding unneeded files to debug
	shutil.move(output_tex_file, debug_folder)

	print(f"Compilation process finished")