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
		print_major("WORKFLOW INITIALIZED")
		self.scraper.login()

		curr_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')

		while self.still_running():
			self.process_jobs_for_query(curr_query)

			if self.still_running():
				curr_query = clankerlib.broaden_query(curr_query, self.candidate_profile)

		print("Current workflow has ended")


	def process_jobs_for_query(self, boolean_search):
		print_major("APPLYING NEW SEARCH QUERY")
		print(f"Current query: {boolean_search}")

		self.scraper.apply_new_query(self.candidate_profile, boolean_search)

		while self.still_running():
			self.process_curr_page()

			if not self.still_running():
				break

			next_page_exists = self.scraper.try_next_page()

			if not next_page_exists:
				print_failure("Next page is not found, exiting the cycle...")
				break

		print("Processing for current query is over")


	def process_curr_page(self):
		print_major("PROCESSING NEW PAGE")

		# Id scraping
		job_ids = self.scraper.scrape_job_ids()
		print(f"Found {len(job_ids)} jobs available")

		# Filtering out seen ids
		job_ids, filtered_out = filters.remove_seen_ids(job_ids, self.website, self.database)

		if not job_ids:
			return
	
		# Applying basic filters
		job_previews = []

		for job_id in job_ids:
			job_preview = self.scraper.scrape_preview_for(job_id)
			print(f"Job preview: {job_preview.title} by {job_preview.publisher}")

			if self.apply_basic_filters(job_preview):
				job_previews.append(job_preview)

			if not self.still_running():
				return

		if not job_previews:
			print_failure("Not a single job passed basic filters")
			return

		# Applying en masse AI filter
		job_previews, filtered_out_dict = filters.en_masse_screening(job_previews, self.candidate_profile)

		for job, reason in filtered_out_dict:
			self.database.record_job(job, self.website, curr_date_time(), "REJECT", reason)

		for job in job_previews:
			self.database.record_job(job, self.website, curr_date_time(), "SUCCESS", "This is temporary")


		time.sleep(3)


		#job_details = self.scraper.scrape_details_for(job_preview)
		# Optimizing desc
		#job_details.desc = clankerlib.optimize_desc(job_details.desc)


	def apply_basic_filters(self, job_preview):
		print_major("APPLYING BASIC FILTERS")

		if filters.is_blacklisted(job_preview, self.candidate_profile):
			print_failure(f"Publisher {job_preview.publisher} is blacklisted, recording and skipping")
			self.database.record_job(job_preview, self.website, curr_date_time(), "BLACKLIST")
			return False
		else:
			print_success(f"Blacklist filter passed")

		dup_job = filters.find_any_duplicate(job_preview, self.candidate_profile, self.database)

		if dup_job:
			print_failure(f"Job is a duplicate of {dup_job.title} by {dup_job.publisher}, recording and skipping")
			self.database.record_job(job_preview, self.website, curr_date_time(), "DUPLICATE", f"Duplicate of {dup_job.job_id} on {self.website}")
			return False
		else:
			print_success(f"Duplicate filter passed")

		print(f"All basic filters passed")

		return True