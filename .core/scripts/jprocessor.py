import time

from misc.colorcoder import print_major
from misc.timemaster import curr_date_time
import process.filters as filters


class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, database, stop_event):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.database = database
		self.stop_event = stop_event


	def run(self):
		print_major("WORKFLOW INITIALIZED")
		self.scraper.login()

		website = self.scraper.get_website_name()
		initial_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		updated_query = initial_query

		# Repeatedly perform new searches
		while not self.stop_event.is_set():
			print_major("APPLYING NEW SEARCH QUERY")
			self.scraper.intitiate_search_for(self.candidate_profile, updated_query)

			# Repeatedly go through pages
			while not self.stop_event.is_set():
				job_ids = self.scraper.scrape_job_ids()
				print_major(f"SCRAPED {len(job_ids)} JOB IDS")

				job_ids, filtered_out = filters.remove_seen_ids(job_ids, website, self.database)
				print_major(f"FILTERED OUT {len(filtered_out)} SEEN IDS")

				scraped_previews = self.scraper.scrape_job_previews(job_ids)
				print_major(f"SCRAPED {len(scraped_previews)} JOB PREVIEWS")

				scraped_previews, filtered_out = filters.remove_blacklisted(scraped_previews, self.candidate_profile)
				self.database.record_jobs(filtered_out, website, curr_date_time(), "BLACKLIST")
				print_major(f"RECORDED AND FILTERED OUT {len(filtered_out)} BLACKLISTED PUBLISHERS")



				scraped_previews, filtered_out = filters.remove_duplicates(scraped_previews, self.candidate_profile, self.database)
				self.database.record_jobs(filtered_out, website, curr_date_time(), "DUPLICATE")
				print_major(f"FILTERED OUT {len(filtered_out)} DUPLICATE JOBS")

				self.database.record_jobs(scraped_previews, website, curr_date_time(), "SUCCESS")
				print_major(f"RECORDED ALL REMAINING {len(scraped_previews)} JOBS AS SUCCESS")

				time.sleep(3)

				self.scraper.try_next_page()