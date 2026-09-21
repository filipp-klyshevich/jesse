import time

import ai.clankerlib as clankerlib
from misc.colorcoder import print_major, print_success, print_failure
from misc.timemaster import curr_date_time
import process.filters as filters


class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, database, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.database = database
		self.stop_event = stop_event

		self.website = self.scraper.get_website_name()


	def still_running(self):
		return not self.stop_event.is_set()


	def run(self):
		print_major("Workflow initialized")
		self.scraper.login()

		curr_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')

		while self.still_running():
			self.process_jobs_for_query(curr_query)

			if self.still_running():
				curr_query = clankerlib.broaden_query(curr_query, self.candidate_profile)

		print("Current workflow has ended")


	def process_jobs_for_query(self, boolean_search):
		print_major("Applying new search query")
		print(f"Current query: {boolean_search}")

		self.scraper.apply_new_query(self.candidate_profile, boolean_search)

		while self.still_running():
			self.process_curr_page()

			if not self.still_running():
				break

			next_page_exists = self.scraper.try_next_page()

			if not next_page_exists:
				break

		print("Processing for current query is over")


	def process_curr_page(self):
		print_major("Processing new page")

		# Scraping new IDs
		job_ids = self.scraper.scrape_job_ids()
		job_ids, filtered_out = filters.remove_seen_ids(job_ids, self.website, self.database)

		if not job_ids:
			return
	
		job_previews = []

		for job_id in job_ids:
			job_preview = self.apply_pre_filter(job_id, job_previews)

			if job_preview:
				job_previews.append(job_preview)

			if not self.still_running():
				return

		if not job_previews:
			print_failure("Not a single job passed basic filters")
			return

		"""# Applying en masse AI filter I DON'T KNOW HOW TO DO IT CUZ IT CLASHES WITH DUP DETECTION ASSUMING EVERY SEEN JOB IS IMMEDIATELY RECORDED
		job_previews, filtered_out_dict = filters.en_masse_screening(job_previews, self.candidate_profile)

		for job, reason in filtered_out_dict:
			self.database.record_job(job, self.website, curr_date_time(), "REJECT", reason)

		for job in job_previews:
			self.database.record_job(job, self.website, curr_date_time(), "SUCCESS", "This is temporary")"""

		time.sleep(3)


	def apply_pre_filter(self, job_id, ongoing_batch):
		print(f"Pre-filtering for id {job_id}")

		job_preview = self.scraper.scrape_preview_for(job_id)

		if filters.is_blacklisted(job_preview, self.candidate_profile):
			self.database.record_job(job_preview, self.website, curr_date_time(), "BLACKLIST")
			return None

		dup_job = filters.find_any_duplicate(job_preview, ongoing_batch, self.candidate_profile, self.database)

		if dup_job:
			self.database.record_job(job_preview, self.website, curr_date_time(), "DUPLICATE", f"{self.website}:{dup_job.job_id}")
			return None

		return job_preview