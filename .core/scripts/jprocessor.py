class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile):
		self.scraper = scraper
		self.candidate_profile = candidate_profile


	def run(self):
		self.scraper.login()

		initial_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		curr_query = initial_query
		print("here I would start processing")