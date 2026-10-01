import math

import ai.clankerlib as clankerlib
from misc.colorcoder import print_success, print_interruption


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


def assert_args_length(cv_args):
	print("Asserting argument lengths")

	pattern = re.compile(r'L(\d+)$')

	for key, value in cv_args.items():
		match = pattern.search(key)

		if not match:
			continue

		max_length = int(match.group(1))
		
		if isinstance(value, list):
			cv_args[key] = [clankerlib.assert_text_length(value, max_length) for item in value]
		else:
			cv_args[key] = clankerlib.assert_text_length(value, max_length)

	return cv_args


def sanitize_latex_string(text):
	if not isinstance(text, str):
		return text

	text = text.replace('\\n', '') # removes broken new lines
	text = text.replace('\\"', '"') # replaces broken quotes
	text = re.sub(r'\s*\\par\s*', r' \\par ', text) # surrounds \par with spaces
	text = re.sub(r'(?<!\\)([&%#])', r'\\\1', text) # escapes &%#
	text = re.sub(r'([{}])\1+', r'\1', text) # remove repeating {}
	
	return text


def sanitize_args(cv_args):
	print("Sanitizing arguments for Latex")

	for key, value in cv_args.items():
		if isinstance(value, list):
			cv_args[key] = [sanitize_latex_string(item) for item in value]
		else:
			cv_args[key] = sanitize_latex_string(value)

	return cv_args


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



'''def compile_cover(pdf_args, company_folder_path):
	# Loading cover template
	plain_template = COVER_TEMPLATE.read_text(encoding="utf-8")

	# Subbing keys
	for key, value in args_dictionary.items():
		if not isinstance(value, list):
			plain_template = plain_template.replace(key, str(value))


	compile_pdf(f"{datagrabber.candidate_static_data()['CANDIDATE-FULL-NAME']} cover", company_folder_path, plain_template)'''


def compile_pdf(file_name, target_path, aux_path, plain_tex):
	# Ensuring needed paths exist
	target_path.mkdir(exist_ok=True)
	aux_path.mkdir(exist_ok=True)
	debug_path = target_path / "debug"
	debug_path.mkdir(exist_ok=True)

	# Generating the tex files
	output_tex_file = target_path / (file_name + ".tex")
	output_tex_file.write_text(plain_tex, encoding="utf-8")

	print(f"Now compiling {file_name}...")

	comp_result = subprocess.run(
		args=[
			"latexmk",
			"-xelatex",
			"-interaction=nonstopmode",
			"--aux-directory=" + str(aux_path),
			"-output-directory=" + str(target_path),
			str(output_tex_file)
		],
		stdout=subprocess.PIPE,
		stderr=subprocess.PIPE
	)

	if (target_path / (file_name + ".pdf")).exists():
		print_success(f"File {file_name} compliled successfully")
	else:
		print_interruption(f"File {file_name} compilation failed")

		comp_error_file = debug_path / f"{file_name} comp error.log"
		comp_error_file.write_text(f"STDOUT:\n{comp_result.stdout}\n\nSTDERR:\n{comp_result.stderr}", encoding="utf-8")

	# Hiding unneeded files to debug
	shutil.move(output_tex_file, debug_path)

	print(f"Compilation process finished")