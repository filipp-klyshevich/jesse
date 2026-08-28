from pathlib import Path
import re
import shutil
import subprocess
from textwrap import dedent

from colorama import Fore, Style

import datagrabber


# ====================================================================================================
#  Building parts of the Latex file
# ====================================================================================================


SECTION_TITLES = {
	"JOB": "WORK HISTORY",
	"PROJECT": "PROJECTS",
	"SCHOOL": "EDUCATION",
	"VOLUNTEER": "VOLUNTEERING"
}


def true_length(text):
	return len(text) - text.count("\\highlight") * 12


def build_sections(args_dictionary, entries, total_bullets):
	# Sort the entries in this order: JOB, PROJECT, SCHOOL, VOLUNTEER
	entries.sort(key=lambda x: (
		re.match(r'[A-Z]+', x).group(),
		int(re.search(r'\d+', x).group())
	))


	# Add extra bullets if summary happens to be short
	summary_length = true_length(args_dictionary["PROFESSIONAL-SUMMARY-L400"])
	total_bullets += (summary_length < 440) + (summary_length < 320)


	# Calculating number of bullets for each entry
	bullets_count_list = [0] * len(entries)
	remaining_bullets = total_bullets

	while remaining_bullets > 0:
		for i in range(len(entries)):
			if bullets_count_list[i] > 0 and "SCHOOL" in entries[i]:
				continue

			bullets_count_list[i] += 1
			remaining_bullets -= 1

			if remaining_bullets == 0:
				break


	# Start building sections
	result = ""
	prev_section = ""

	for i in range(len(entries)):
		entry = entries[i]
		curr_section = ''.join(c for c in entry if not c.isdigit())

		# Entries are sorted, so new entry type = new section
		if curr_section != prev_section:
			section_title = SECTION_TITLES[curr_section]
			result += f"""\\section*{{{section_title}}}

			"""

		# Start of a new entry
		entry_title = args_dictionary[f"{entry}-TITLE-L50"]
		entry_dates = args_dictionary[f"{entry}-DATES-L18"]

		result += f"""\\entry
		{{{entry_title}}}
		{{{entry_dates}}}
		{{
		"""

		# Filling out bullets
		entry_lines = args_dictionary[f"{entry}-BULLETS-L110"]
		
		for j in range(min(bullets_count_list[i], len(entry_lines))):
			result += f"""\\item {entry_lines[j]}
			"""

		# Entry complete
		result += """}

		"""

		prev_section = curr_section


	# Cleaning up for Latex
	return dedent(result)


def build_languages(args_dictionary):
	languages = args_dictionary["CANDIDATE-LANGUAGES"]
	result = ""

	for language in languages:
		result += f"""\\item {language}
		"""

	return result



# ====================================================================================================
#  Compiling Latex pdfs
# ====================================================================================================


OUTPUT_DIR = Path(".OUTPUT")
ASSETS_DIR = Path("assets")

CV_TEMPLATE = ASSETS_DIR / "cv_template.tex"
COVER_TEMPLATE = ASSETS_DIR / "cover_template.tex"


def compile_cv(args_dictionary, generated_sections, languages_section, company_folder_path):
	# Loading cv template
	plain_template = CV_TEMPLATE.read_text(encoding="utf-8")

	# Subbing sections and keys
	plain_template = plain_template.replace("GENERATED-SECTIONS", generated_sections)
	plain_template = plain_template.replace("GENERATED-LANGUAGES", languages_section)

	for key, value in args_dictionary.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	compile_pdf(f"{datagrabber.candidate_static_data()['CANDIDATE-FULL-NAME']} CV", company_folder_path, plain_template)



def compile_cover(args_dictionary, company_folder_path):
	# Loading cover template
	plain_template = COVER_TEMPLATE.read_text(encoding="utf-8")

	# Subbing keys
	for key, value in args_dictionary.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	compile_pdf(f"{datagrabber.candidate_static_data()['CANDIDATE-FULL-NAME']} cover", company_folder_path, plain_template)


def compile_pdf(file_name, folder_path, plain_tex):
	# Ensuring the paths exists
	folder_path.mkdir(exist_ok=True)
	debug_folder_path = folder_path / "debug"
	debug_folder_path.mkdir(exist_ok=True)


	# Generating the files
	output_tex_file = folder_path / (file_name + ".tex")
	output_tex_file.write_text(plain_tex, encoding="utf-8")

	print(f"NOW COMPILING {file_name}...")

	comp_result = subprocess.run(
		args=[
			"latexmk",
			"-xelatex",
			"-interaction=nonstopmode",
			"--aux-directory=latex_aux",
			"-output-directory=" + str(folder_path),
			str(output_tex_file)
		],
		stdout=subprocess.PIPE,
		stderr=subprocess.PIPE
	)

	if (folder_path / (file_name + ".pdf")).exists():
		print(f"{Fore.GREEN}FILE {file_name} COMPILED SUCCESSFULLY{Style.RESET_ALL}")
	else:
		print(f"{Fore.RED}FILE {file_name} COMPILATION FAILED{Style.RESET_ALL}")

		comp_error_file = debug_folder_path / f"{file_name} comp error.log"
		comp_error_file.write_text(f"STDOUT:\n{comp_result.stdout}\n\nSTDERR:\n{comp_result.stderr}", encoding="utf-8")


	# Moving some files to debug
	shutil.move(output_tex_file, debug_folder_path)

	if (folder_path / "texput.log").exists():
		shutil.move(folder_path / "texput.log", debug_folder_path)