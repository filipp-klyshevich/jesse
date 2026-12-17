from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import signal
from threading import Event
import traceback

from dotenv import load_dotenv

from data.database_manager import DatabaseManager
from misc.candidate_profile import CandidateProfile
from misc.logger import Logger
from misc.timemaster import curr_date_time
from process.jprocessor import JobSearchWorkflow
from scrapers.ld_scraper import LinkedInScraper



def main():
	load_dotenv(".core/.env")

	logger = Logger()
	logger.major("Program started - Jesse V4")
	error_level = 0
	database = None


	# Shutdown sequence setup
	stop_event = Event()

	def request_shutdown(signum, frame):
		logger.interruption("Shutdown requested, initializing...")
		stop_event.set()

	signal.signal(signal.SIGINT, request_shutdown)


	try:
		database = DatabaseManager(logger)

		# Retrieving or requesting user name
		Path("users").mkdir(parents=True, exist_ok=True)
		prev_user_path = Path("users/prev_user")
		candidate_name = prev_user_path.read_text(encoding="utf-8") if prev_user_path.is_file() else ""

		if candidate_name and database.exists("users", name=candidate_name):
			logger.plain(f"Previous user: {candidate_name}, continue using their profile?")
			if logger.ask_input("Choose y/n: ").strip().lower() not in ("y", "yes"):
				candidate_name = ""
		
		while not database.exists("users", name=candidate_name):
			candidate_name = logger.ask_input("Provide an existing candidate name: ").strip().lower().replace(" ", "_")

		prev_user_path.write_text(candidate_name, encoding="utf-8")
	

		# Loading candidate-specific components
		candidate_profile = CandidateProfile(candidate_name, logger)
		database.record_session_init(candidate_name, curr_date_time())


		# Launching the main workflow
		with LinkedInScraper() as scraper, ThreadPoolExecutor(max_workers=1) as thread_executor:
			workflow = JobSearchWorkflow(scraper, thread_executor, candidate_profile, database, logger, stop_event)
			workflow.run()

	except Exception as e:
		error_level = 1
		logger.interruption("Encountered unhandled exception, stopping the program...")
		logger.plain(f"{type(e).__name__}: {e}")
		logger.plain(traceback.format_exc())


	# Properly terminating the database
	if database:
		status = 'ERROR' if error_level else 'INTERRUPTION' if stop_event.is_set() else 'SUCCESS'
		database.record_session_end(curr_date_time(), status)
		database.terminate()


	# Cleaning up garbage
	shutil.rmtree("latest_logs", ignore_errors=True)
	shutil.rmtree("downloaded_files", ignore_errors=True)

	logger.major("Program execution is over")



if __name__ == "__main__":
	main()