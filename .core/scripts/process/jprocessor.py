import time
import re

import ai.clankerlib as clankerlib
from misc.job_file_record import JobFileRecord
from misc.scraped_job import ScrapedJob
from misc.timemaster import curr_date_time, get_formatted_curr_date
import process.filters as filters
import process.pdfmaster as pdfmaster



class JobSearchWorkflow:
	def __init__(self, scraper, candidate_profile, database, logger, stop_event, session_id):
		self.scraper = scraper
		self.candidate_profile = candidate_profile
		self.database = database
		self.logger = logger
		self.stop_event = stop_event
		self.session_id = session_id

		self.patience = self.get_max_patience()
		self.gemini_down = False



	def still_running(self):
		return not self.stop_event.is_set()



	def add_patience(self, amount):
		self.patience = max(min(self.patience + amount, self.get_max_patience()), 0)
		self.logger.eyesore(f"Patience: {self.patience}")



	def get_max_patience(self):
		patience = { "24h": 30, "week": 50, "month": 80, "any": 80 }
		return patience[self.candidate_profile.get_static_data("FILTER-DATE-RANGE")]



	def run(self):
		self.logger.major("Workflow initialized")

		self.scraper.login(self)

		locations = self.candidate_profile.get_static_data("FILTER-LOCATIONS")

		for location_data in locations:
			self.process_location(location_data)

			if not self.still_running():
				break

		self.logger.plain("Current workflow has ended")



	def process_location(self, location_data):
		self.logger.major(f"Processing location {location_data.get('GEO-ID')}")

		curr_query = self.candidate_profile.get_static_data('FILTER-SEARCH-QUERY')
		self.add_patience(self.get_max_patience())
		self.query_successful = True
		self.any_new_job = True

		while self.still_running():
			self.process_jobs_for_query(curr_query, location_data)

			if self.patience <= 0:
				break

			if self.still_running():
				curr_query = clankerlib.broaden_query(curr_query, self)

		self.logger.plain("Processing for this location is over")



	def process_jobs_for_query(self, boolean_search, location_data):
		self.logger.major("Applying new search query")
		self.logger.plain(f"Current query: {boolean_search}")

		self.scraper.apply_new_query(boolean_search, location_data, self)

		while self.still_running():
			self.process_curr_page()

			if not self.still_running() or self.patience <= 0:
				break

			next_page_exists = self.scraper.try_next_page(self)

			if not next_page_exists:
				break

		if not self.any_new_job:
			self.logger.interruption("A new query didn't yield a single new posting, something is wrong; stopping the session...")
			self.stop_event.set()
			return

		self.any_new_job = False

		self.logger.plain("Processing for current query is over")

		self.add_patience(10 if self.query_successful and self.patience > 0 else -20)
		self.query_successful = False



	def process_curr_page(self):
		self.logger.major("Processing new page")

		# Scraping unseen IDs
		job_ids = self.scraper.scrape_job_ids(self)
		job_ids, filtered_out = filters.remove_seen_ids(job_ids, self)

		if not job_ids:
			return

		self.any_new_job = True

	
		# Preview scraping and initial filtering
		job_previews = self.get_pre_filtered_previews(job_ids)
		
		if not job_previews:
			return


		# En masse AI screening
		self.logger.major("Performing AI screening")
		job_previews, filtered_out_dict = filters.en_masse_ai_screening(job_previews, self)

		for job, reason in filtered_out_dict.items():
			self.database.record_job(job, curr_date_time(), "REJECT", reason)

		self.add_patience(-1 * len(filtered_out_dict))


		# Individual job processing
		for job_preview in job_previews:
			self.fully_process_job(job_preview)

			if self.patience <= 0:
				self.logger.failure("Ran out of patience, time to switch locations")
				return

			if not self.still_running():
				return

			
		self.logger.plain("Current page is finished")



	def get_pre_filtered_previews(self, job_ids):
		accepted_previews = []

		for job_id in job_ids:
			self.logger.major(f"Pre-filtering for id {job_id}")

			job_preview = self.scraper.scrape_preview_for(job_id, self)

			if not job_preview:
				continue


			# Blacklist filter
			if filters.is_blacklisted(job_preview, self):
				self.database.record_job(job_preview, curr_date_time(), "BLACKLIST")
				continue


			# Duplicate filter
			dup_job = filters.find_any_duplicate(job_preview, accepted_previews, self)

			if dup_job:
				self.database.record_job(job_preview, curr_date_time(), "DUPLICATE", f"{dup_job.website}:{dup_job.job_id}")
				continue


			# All passed
			accepted_previews.append(job_preview)

			if not self.still_running():
				return

		return accepted_previews



	def fully_process_job(self, job_preview):
		self.logger.major(f"Evaluating job {job_preview.title}")

		job_details_unopt = self.scraper.scrape_details_for(job_preview, self)

		if not job_details_unopt:
			self.logger.eyesore("returning early!")  # debug output, remove
			return
		

		# Language filter
		result, lang_code = filters.is_valid_lang(job_details_unopt, self)

		if not lang_code:
			self.logger.interruption("Language filter returned null code, something went wrong")
			return

		if not result:
			self.database.record_job(job_details_unopt, curr_date_time(), "INVALID_LANG", lang_code)
			return


		# Optimizing description
		optimized_desc = clankerlib.optimize_desc(job_details_unopt.desc, self)
		job_details = ScrapedJob(*job_details_unopt.pack_tuple(5), optimized_desc)


		# Final evaluation
		result, reason, entries = filters.evaluate_offer(job_details, self)

		if not reason and not entries:
			self.logger.plain("Final evaluation returned all nulls, something went wrong")
			return

		if not result:
			self.database.record_job(job_details_unopt, curr_date_time(), "REJECT", reason)  # recording unopt. desc is intentional
			self.add_patience(-2)
			return

		self.add_patience(10)
		self.query_successful = True

		self.logger.major(f"Preparing to generate PDF")


		# Setting up the folder
		recorder = JobFileRecord(job_details, self)

		recorder.write_debug("session", str(self.session_id))
		recorder.write_debug("opt_desc", job_details.desc)
		recorder.write("job_posting", f"[InternetShortcut]\nURL={job_details.url}", "url")

		
		# Segregating entries into non-edu
		dynamic_entries = [entry for entry in entries if not entry.startswith("SCHOOL")]
		max_bullets_entry, total_extra_bullets = pdfmaster.extra_bullets_per_entry(entries, dynamic_entries)


		# Generating PDF args
		cv_args = clankerlib.generate_cv_args(job_details, entries, max_bullets_entry, recorder, self)

		if not cv_args:
			self.logger.plain("CV args gen returned null, something went wrong")
			return

		cv_args = self.assert_args_length(cv_args)

		if self.candidate_profile.should_generate_cover():
			cv_args["COVER-LETTER-BODY-L1600"] = clankerlib.generate_cover_body(job_details, entries, recorder, self)

			if not cv_args["COVER-LETTER-BODY-L1600"]:
				self.logger.plain("Cover body gen returned null, something went wrong")
				return
		

		# Adding static data and technical args
		cv_args.update(self.candidate_profile.get_full_static_data())

		cv_args["CANDIDATE-NAME-FONT-SIZE"] = min(30, 45 - len(cv_args["CANDIDATE-FULL-NAME"]))

		for i in range(0, 5):
			cv_args[f"HARD-SKILL-L24-{i+1}"] = cv_args["HARD-SKILLS-L24"][i]
			cv_args[f"SOFT-SKILL-L24-{i+1}"] = cv_args["SOFT-SKILLS-L24"][i]

		if self.candidate_profile.should_generate_cover():
			cv_args["COVER-LETTER-FONT-SIZE"] = pdfmaster.cover_font_size(cv_args["COVER-LETTER-BODY-L1600"])
			cv_args["CURR-DATE"] = get_formatted_curr_date()

		cv_args = self.sanitize_args(cv_args)
			

		# Compiling PDFs
		pdfmaster.compile_cv(cv_args, entries, total_extra_bullets, recorder, self)
		if self.candidate_profile.should_generate_cover():
			pdfmaster.compile_cover(cv_args, recorder, self)


		self.database.record_job(job_details_unopt, curr_date_time(), "SUCCESS")  # recording unopt. desc is intentional
		self.logger.plain(f"Processing for role {job_details.title} is finished")



	def assert_args_length(self, cv_args):
		self.logger.plain("Asserting argument lengths")

		pattern = re.compile(r'L(\d+)$')

		for key, value in cv_args.items():
			match = pattern.search(key)

			if not match:
				continue

			max_length = int(match.group(1))
		
			if isinstance(value, list):
				cv_args[key] = [clankerlib.assert_text_length(item, max_length, self) for item in value]
			else:
				cv_args[key] = clankerlib.assert_text_length(value, max_length, self)

		return cv_args



	def sanitize_args(self, cv_args):
		self.logger.plain("Sanitizing arguments for Latex")

		for key, value in cv_args.items():
			if isinstance(value, list):
				cv_args[key] = [pdfmaster.sanitize_latex_text(item) for item in value]
			else:
				cv_args[key] = pdfmaster.sanitize_latex_text(value)

		return cv_args