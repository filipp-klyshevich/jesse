from pathlib import Path
import signal
from threading import Event

from dotenv import load_dotenv

from containers.candidate_profile import CandidateProfile
from data.database_manager import DatabaseManager
from misc.colorcoder import print_major, print_interruption, ask_input
from process.jprocessor import JobSearchWorkflow
from scrapers.ld_scraper import LinkedInScraper


def main():
	print_major("Program started - Jesse V4")

	# Loading env variables
	load_dotenv(".core/.env")


	# Shutdown sequence setup
	stop_event = Event()

	def request_shutdown(signum, frame):
		print_interruption("Shutdown requested, initializing...")
		stop_event.set()

	signal.signal(signal.SIGINT, request_shutdown)


	# Loading user name
	Path("users").mkdir(parents=True, exist_ok=True)
	prev_user_path = Path("users/prev_user")
	candidate_name = prev_user_path.read_text(encoding="utf-8") if prev_user_path.is_file() else "?"

	if candidate_name != "?":
		print(f"Previous user: {candidate_name}, continue using their profile?")
		if ask_input("Choose y/n: ").lower() not in "yes":
			candidate_name = "?"
	
	while not Path(f"users/{candidate_name}").is_dir():
		candidate_name = ask_input("Provide an existing candidate name: ").strip().lower().replace(" ", "_")
	

	# Loading components
	candidate_profile = CandidateProfile(candidate_name)
	database = DatabaseManager(candidate_name)

	with LinkedInScraper() as scraper:
		workflow = JobSearchWorkflow(scraper, candidate_profile, database, stop_event)
		workflow.run()

	database.terminate()

	print_major("Program execution finished successfully")


if __name__ == "__main__":
	main()