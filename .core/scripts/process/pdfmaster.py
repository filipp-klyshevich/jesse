import math


def bullets_per_dynamic_entry(all_entries, dynamic_entries):
	sections_amount = len({''.join(c for c in entry if not c.isdigit()) for entry in all_entries})
	extra_space = 420 - 38 * sections_amount - 40 * len(all_entries)
	total_dynamic_bullets = math.floor(extra_space / 15.5) + len(dynamic_entries)
	max_bullets_per_de = math.ceil(total_dynamic_bullets / len(dynamic_entries))

	return max_bullets_per_de, total_dynamic_bullets


def true_length(text):
	return len(text) - text.count("\\highlight") * 12
