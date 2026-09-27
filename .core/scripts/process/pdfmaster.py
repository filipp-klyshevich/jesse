import math

import ai.clankerlib as clankerlib


def bullets_per_dynamic_entry(all_entries, dynamic_entries):
	sections_amount = len({''.join(c for c in entry if not c.isdigit()) for entry in all_entries})
	extra_space = 420 - 38 * sections_amount - 40 * len(all_entries)
	total_dynamic_bullets = math.floor(extra_space / 15.5) + len(dynamic_entries)
	max_bullets_per_de = math.ceil(total_dynamic_bullets / len(dynamic_entries))

	return max_bullets_per_de, total_dynamic_bullets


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