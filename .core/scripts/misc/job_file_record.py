from pathlib import Path
import shutil


class JobFileRecord:
	def __init__(self, job_details, candidate_profile):
		self.candidate_profile = candidate_profiles

		output_folder = self.candidate_profile.get_user_folder() / "output"
		record_name = self.sanitize_folder_name(f"{job_details.publisher} - {job_details.title}")

		# Adding Rs at the end if this job is an accepted repost
		while self.record_already_exists(output_folder / record_name):
			record_name = record_name + (" " if not record_name.endswith((" ", "R")) else "") + "R"

		self.record_folder = output_folder / record_name
		self.record_folder.mkdir(parents=True, exist_ok=False)

		self.debug_folder = self.record_folder / "debug"
		self.debug_folder.mkdir(parents=True, exist_ok=False)



	def sanitize_folder_name(self, text):
		text = "".join(c for c in text if c not in r'\/:*?%"<>|').strip() # remove prohibited symbols
		text = re.sub(r'\s+', ' ', text) # normalize whitespaces
		return text
	


	def record_already_exists(self, record_folder):
		if not record_folder.exists():
			return False

		if not any(record_folder.glob("*.pdf")):
			shutil.rmtree(record_folder)
			return False

		return True
