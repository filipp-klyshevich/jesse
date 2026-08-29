import signal
from threading import Event

from colorama import Fore, Style
from dotenv import load_dotenv

from data.candidate_profile import CandidateProfile
from jprocessor import JobSearchWorkflow
from scrapers.ld_scraper import LinkedInScraper


def request_shutdown(signum, frame):
	print(f"{Fore.RED}SHUTDOWN REQUESTED, INITIALIZING...{Style.RESET_ALL}")
	stop_event.set()


def main():
	print(f"{Fore.MAGENTA}PROGRAM STARTED - JESSE V4{Style.RESET_ALL}")

	# Shutdown sequence
	stop_event = Event()
	signal.signal(signal.SIGINT, request_shutdown)

	# Loading env variables
	load_dotenv(".core/.env")

	# Loading components
	candidate_profile = CandidateProfile()

	with LinkedInScraper() as scraper:
		workflow = JobSearchWorkflow(scraper, candidate_profile, stop_event)
		workflow.run()


if __name__ == "__main__":
	main()


"""
Note to self about colors
MAGENTA - major events
GREEN - successful results
YELLOW - unsuccessful results, abort operation
RED - errors and interruptions
CYAN - AI thinking
"""