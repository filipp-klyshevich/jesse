import signal
from threading import Event

from dotenv import load_dotenv

from data.candidate_profile import CandidateProfile
from jprocessor import JobSearchWorkflow
from misc.colorcoder import print_major, print_interruption
from scrapers.ld_scraper import LinkedInScraper


def main():
	print_major("PROGRAM STARTED - JESSE V4")

	# Shutdown sequence
	stop_event = Event()

	def request_shutdown(signum, frame):
		print_interruption("SHUTDOWN REQUESTED, INITIALIZING...")
		stop_event.set()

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