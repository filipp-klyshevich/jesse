from pathlib import Path
import re
import shutil

from misc.colorcoder import print_interruption


class JobFileRecord:
	def __init__(self, job_details, candidate_profile):
		self.candidate_profile = candidate_profile

		output_folder = self.candidate_profile.get_user_folder() / "output"
		record_name = self.sanitize_folder_name(f"{job_details.publisher} - {job_details.title}")

		# Adding Rs at the end if this job is an accepted repost
		while self.record_already_exists(output_folder / record_name):
			record_name = record_name + (" " if not record_name.endswith((" ", "R")) else "") + "R"

		self.record_folder = output_folder / record_name
		self.record_folder.mkdir(parents=True, exist_ok=False)

		self.debug_folder = self.record_folder / "debug"
		self.debug_folder.mkdir(parents=True, exist_ok=False)


	def write(self, file_name, text, ext="txt"):
		record_file = self.record_folder / f"{file_name}.{ext}"
		record_file.write_text(text, encoding="utf-8")

		return record_file


	def write_debug(self, file_name, text, ext="txt"):
		debug_file = self.debug_folder / f"{file_name}.{ext}"
		debug_file.write_text(text, encoding="utf-8")

		return debug_file


	def move_to_debug(self, file_path):
		shutil.move(file_path, self.debug_folder)


	def exists_file(self, file_name, ext="pdf"):
		return (self.record_folder / f"{file_name}.{ext}").exists()


	def sanitize_folder_name(self, text):
		text = "".join(c for c in text if c not in r'\/:*?%"<>|').strip() # remove prohibited symbols
		text = re.sub(r'\s+', ' ', text) # normalize whitespaces
		return text
	

	def record_already_exists(self, record_folder):
		if not record_folder.exists():
			return False

		if not any(record_folder.glob("*.pdf")):
			print_interruption(f"Found and removed incomplete record {record_folder.name}")
			shutil.rmtree(record_folder)

			return False

		return True
