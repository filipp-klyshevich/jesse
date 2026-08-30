import time

from colorama import Fore, Style


class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.stop_event = stop_event


	def run(self):
		print(f"\n{Fore.MAGENTA}{Style.BRIGHT}WORKFLOW INITIALIZED{Style.RESET_ALL}")
		self.scraper.login()

		initial_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		updated_query = initial_query

		while not self.stop_event.is_set():
			self.scraper.search_jobs_for(self.candidate_profile, updated_query)

			while not self.stop_event.is_set():
				partial_job_list = self.scraper.scrape_partial_job_info()

				for job in partial_job_list:
					print(f"ID: {job.posting_id} TITLE: {job.title} PUBLISHER: {job.publisher}")
					time.sleep(1)

			self.scraper.try_next_page()