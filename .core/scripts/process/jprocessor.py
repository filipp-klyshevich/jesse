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

			page_exists = self.scraper.try_next_page()

			if not page_exists:
				print_failure("Next page is not found, exiting the cycle...")
				break

		print("Processing for current query is over")


	def process_curr_page(self):
		print_major("PROCESSING NEW PAGE")

		job_ids = self.scraper.scrape_job_ids()
		print(f"Found {len(job_ids)} jobs available")

		job_ids, filtered_out = filters.remove_seen_ids(job_ids, self.website, self.database)

		if job_ids:
			print_success(f"Filtered out {len(filtered_out)} seen ids, {len(job_ids)} remaining")
		else:
			print_failure("No new jobs present on the page")

		for job_id in job_ids:
			self.process_job(job_id)

			if not self.still_running():
				break
			
		print("Current page is done")


	def process_job(self, job_id):
		print_major("PRE-PROCESSING NEXT JOB ON THE LIST")

		# Filtering

		job_preview = self.scraper.scrape_preview_for(job_id)
		print(f"Job preview: {job_preview.title} by {job_preview.publisher}")

		if filters.is_blacklisted(job_preview, self.candidate_profile):
			print_failure(f"Publisher {job_preview.publisher} is blacklisted, recording and skipping")
			self.database.record_job(job_preview, self.website, curr_date_time(), "BLACKLIST")
			return
		else:
			print_success(f"Blacklist filter passed")

		dup_job = filters.find_any_duplicate(job_preview, self.candidate_profile, self.database)

		if dup_job:
			print_failure(f"Job is a duplicate of {dup_job.title} by {dup_job.publisher}, recording and skipping")
			self.database.record_job(job_preview, self.website, curr_date_time(), "DUPLICATE", f"Duplicate of {dup_job.job_id} on {self.website}")
			return
		else:
			print_success(f"Duplicate filter passed")

		# Filter passed, scraping details
		job_details = self.scraper.scrape_details_for(job_preview)
		print(f"All filters passed, continue processing: {job_details.title} by {job_details.publisher}")

		# Optimizing desc
		job_details.desc = clankerlib.optimize_desc(job_details.desc)


		time.sleep(2)