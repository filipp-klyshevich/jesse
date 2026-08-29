class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.stop_event = stop_event


	def run(self):
		self.scraper.login()

		initial_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		updated_query = initial_query

		while True:
			scraper.load_jobs_for(candidate_profile, updated_query)