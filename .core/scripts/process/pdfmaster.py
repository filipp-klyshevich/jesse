import math
from pathlib import Path
import re
import shutil
import subprocess
from textwrap import dedent


SECTION_TITLES = {
	"JOB": "WORK HISTORY",
	"PROJECT": "PROJECTS \\& ACTIVITIES",
	"SCHOOL": "EDUCATION",
	"VOLUNTEER": "VOLUNTEERING"
}

ASSETS_DIR = Path(".core/assets")

CV_TEMPLATE = ASSETS_DIR / "cv_template.tex"
COVER_TEMPLATE = ASSETS_DIR / "cover_template.tex"



def extra_bullets_per_entry(all_entries, dynamic_entries):
	sections_amount = len({''.join(c for c in entry if not c.isdigit()) for entry in all_entries})
	extra_space = 420 - 38 * sections_amount - 40 * len(all_entries)
	total_extra_bullets = math.floor(extra_space / 15.5)
	max_bullets_entry = math.ceil(total_extra_bullets / len(dynamic_entries)) + 1

	return max_bullets_entry, total_extra_bullets



def true_length(text):
	return len(text) - text.count("\\highlight") * 12



def is_overcapped(text, max_length):
	length = true_length(text)
	return length > (max_length * 1.1) and (length - max_length) > 10



def cover_font_size(covery_body):
	n_para = covery_body.count("\\par")
	font_size = (18 - 0.002112 * len(covery_body) - 0.76666 * n_para) / (1 - 0.04055 * n_para)
	font_size = min(11, round(font_size, 1))

	return font_size



def sanitize_latex_text(text):
	if not isinstance(text, str):
		return text

	text = text.replace('\\n', '') # removes broken new lines
	text = text.replace('\\"', '"') # replaces broken quotes
	text = re.sub(r'\s*\\par\s*', r' \\par ', text) # surrounds \par with spaces
	text = re.sub(r'(?<!\\)([&%#$_])', r'\\\1', text) # escapes &%#$_
	text = re.sub(r'([{}])\1+', r'\1', text) # remove repeating {}
	
	return text



def build_sections(cv_args, entries, total_extra_bullets):
	# Sort the entries in this order: JOB, PROJECT, SCHOOL, VOLUNTEER
	entries.sort(key=lambda x: (
		re.match(r'[A-Z]+', x).group(),
		int(re.search(r'\d+', x).group())
	))


	# Add extra bullets if summary happens to be short
	summary_length = true_length(cv_args["PROFESSIONAL-SUMMARY-L400"])
	total_extra_bullets += (summary_length < 320)


	# Calculating number of bullets for each entry
	entries_count = len(entries)
	bullets_count_list = [1] * entries_count
	remaining_extra_bullets = total_extra_bullets

	dynamic_indices = [i for i, entry in enumerate(entries) if not entry.startswith("SCHOOL")]

	while remaining_extra_bullets > 0 and dynamic_indices:
		for i in dynamic_indices[:remaining_extra_bullets]:
			bullets_count_list[i] += 1
			remaining_extra_bullets -= 1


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



def compile_cv(cv_args, entries, total_extra_bullets, recorder, context):
	context.logger.plain("Building CV tex template")

	# Pre-generating exp / lang sections
	generated_sections = build_sections(cv_args, entries, total_extra_bullets)
	languages_section = build_languages(cv_args)

	# Subbing these sections
	plain_template = CV_TEMPLATE.read_text(encoding="utf-8")
	plain_template = plain_template.replace("GENERATED-SECTIONS", generated_sections)
	plain_template = plain_template.replace("GENERATED-LANGUAGES", languages_section)


	# Subbing the rest of the args
	for key, value in cv_args.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	cand_name = cv_args['CANDIDATE-FULL-NAME']
	compile_pdf(f"{cand_name} CV", plain_template, recorder, context)



def compile_cover(cover_args, recorder, context):
	context.logger.plain("Building cover tex template")

	# Loading cover template
	plain_template = COVER_TEMPLATE.read_text(encoding="utf-8")

	# Subbing args
	for key, value in cover_args.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	cand_name = cover_args['CANDIDATE-FULL-NAME']
	compile_pdf(f"{cand_name} cover", plain_template, recorder, context)



def compile_pdf(file_name, plain_tex, recorder, context):
	context.logger.plain(f"Now compiling {file_name}...")

	output_tex_file = recorder.write(file_name, plain_tex, "tex")
	comp_dir = output_tex_file.parent.resolve()
	aux_folder = context.candidate_profile.get_aux_folder()

	comp_result = context.stealthy.run_while_waiting(
		subprocess.run,
		args=[
			"latexmk",
			"-xelatex",
			"-interaction=nonstopmode",
			"-halt-on-error",
			"--aux-directory=" + str(aux_folder.resolve()),
			"-output-directory=.",
			output_tex_file.name
		],
		cwd=comp_dir,
		stdout=subprocess.PIPE,
		stderr=subprocess.PIPE,
		creationflags=subprocess.CREATE_NO_WINDOW
	)


	comp_successful = comp_result.returncode == 0 and recorder.exists_file(file_name, "pdf")

	if comp_successful:
		context.logger.success(f"File {file_name} compliled successfully")
	else:
		err_text = f"STDOUT:\n{comp_result.stdout}\n\nSTDERR:\n{comp_result.stderr}"
		context.logger.interruption(f"File {file_name} compilation failed")
		context.logger.write_log(err_text)
		recorder.write_debug(f"{file_name} comp error", err_text)

	# Hiding unneeded files to debug
	recorder.move_to_debug(output_tex_file)

	if not comp_successful:
		raise RuntimeError(f"Failed to compile PDF: {file_name}")

	context.logger.plain(f"Compilation process finished")