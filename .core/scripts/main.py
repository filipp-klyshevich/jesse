from dotenv import load_dotenv

from data.candidate_profile import CandidateProfile
from jprocessor import JobSearchWorkflow
from scrapers.ld_scraper import LinkedInScraper


def main():
	# Loading env variables
	load_dotenv(".core/.env")

	# Loading components
	candidate_profile = CandidateProfile()

	with LinkedInScraper() as scraper:
		workflow = JobSearchWorkflow(scraper, candidate_profile)
		workflow.run()


if __name__ == "__main__":
	main()