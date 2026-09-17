import time

from misc.colorcoder import print_major, print_success, print_failure
from misc.timemaster import curr_date_time
import process.filters as filters


class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, database, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.database = database
		self.stop_event = stop_event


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
		print(f"New query: {boolean_search}")

		self.scraper.apply_new_query(self.candidate_profile, boolean_search)

		while self.still_running():
			self.process_curr_page()

			if not self.still_running():
				break

			page_exists = self.scraper.try_next_page()

			if not page_exists:
				print("Next page is not found, exiting the cycle...")
				break

		print("Processing for current query is over")


	def process_curr_page(self):
		website = self.scraper.get_website_name()
		job_ids = self.scraper.scrape_job_ids()

		print_major(f"PROCESSING NEW PAGE WITH {len(job_ids)} JOBS")

		job_ids, filtered_out = filters.remove_seen_ids(job_ids, website, self.database)
		print_major(f"FILTERED OUT {len(filtered_out)} SEEN IDS")

		# Go through all new job ids
		for job_id in job_ids:
			job_preview = self.scraper.scrape_preview_for(job_id)
			print_major(f"SCRAPED JOB PREVIEW: {job_preview.title} BY {job_preview.publisher}")

			if filters.is_blacklisted(job_preview, self.candidate_profile):
				print_failure(f"PUBLISHER {job_preview.publisher} IS BLACKLISTED, RECORDING AND SKIPPING")
				self.database.record_job(job_preview, website, curr_date_time(), "BLACKLIST")
				continue
			else:
				print_success(f"BLACKLIST FILTER PASSED")

			dup_job = filters.find_any_duplicate(job_preview, self.candidate_profile, self.database)

			if dup_job:
				print_failure(f"JOB IS A DUPLICATE OF {dup_job.title} BY {dup_job.publisher}, RECORDING AND SKIPPING")
				self.database.record_job(job_preview, website, curr_date_time(), "DUPLICATE", f"Duplicate of {dup_job.job_id} on {website}")
				continue
			else:
				print_success(f"DUPLICATE FILTER PASSED")

			self.database.record_job(job_preview, website, curr_date_time(), "SUCCESS")
			print_success(f"RECORDED THE JOB AS SUCCESS - THIS IS TEMPORARY")

			if self.stop_event.is_set():
				break

			time.sleep(2)