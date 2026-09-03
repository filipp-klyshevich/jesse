import time

from misc.colorcoder import print_major


class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, database, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.database = database
		self.stop_event = stop_event


	def run(self):
		print_major("WORKFLOW INITIALIZED")
		self.scraper.login()

		initial_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		updated_query = initial_query

		# Repeatedly perform new searches
		while not self.stop_event.is_set():
			self.scraper.intitiate_search_for(self.candidate_profile, updated_query)

			# Repeatedly go through pages
			while not self.stop_event.is_set():
				job_ids = scraper.scrape_job_ids()
				print(f"FOUND {len(job_ids)} JOBS")

				job_ids, filtered_out = database.filter_seen_ids(job_ids, scraper.get_website_name())
				print(f"FILTERED OUT {len(filtered_out)} SEEN IDS")

				scraped_jobs = self.scraper.scrape_partial_info(job_ids)

			self.scraper.try_next_page()