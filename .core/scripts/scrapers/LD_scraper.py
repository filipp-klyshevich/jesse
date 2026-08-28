import os

from colorama import Fore, Style
from dotenv import load_dotenv
from seleniumbase import SB
from seleniumbase.common.exceptions import NoSuchElementException
from seleniumbase.common.exceptions import TimeoutException

import clankerlib
import datagrabber
import idrec
import jprocessor
import soundboard
from stealthy import simulate_idle_wait



START_URL = "www.linkedin.com/jobs/"
FULL_URL = "www.linkedin.com/jobs/search/?origin=CLASSIC_SEARCH_MODE_FROM_SEMANTIC"


# Loading passwords and API keys
load_dotenv()

with SB(uc=True, test=True) as sb:
    # Linkedin login
    print(f"{Fore.YELLOW}LOGGING IN{Style.RESET_ALL}")

    sb.activate_cdp_mode()
    sb.goto(START_URL)
    sb.type("#session_key", os.getenv("ACC_LOGIN"))
    sb.type("#session_password", os.getenv("ACC_PASSWORD") + "\n")
    soundboard.whenSwitchingPages()
    sb.wait_for_ready_state_complete()


    # Pause for captcha
    if START_URL not in sb.get_current_url():
        for i in range(60): # waiting 60s max
            sb.sleep(1)

            # Slight delay
            if i == 2:
                print("CAPTCHA ENCOUNTERED")
                soundboard.whenCaptcha()

            if START_URL in sb.get_current_url():
                sb.wait_for_ready_state_complete()
                break
        else:
            raise TimeoutException("Captcha not passed")


    # Candidate data with filter settings
    candidate_data = datagrabber.candidate_static_data()
    search_query = candidate_data['FILTER-SEARCH-QUERY']


    # Looping through procedurally broadened search queries
    while True:
        # Building and opening a new search URL
        target_url = FULL_URL
        target_url += "&geoId=" + candidate_data['FILTER-GEO-ID']
        target_url += "&f_E=" + "%2C".join(candidate_data["FILTER-EXP-LEVELS"])
        target_url += "&f_WT=" + "%2C".join(candidate_data["FILTER-WORK-MODES"])
        target_url += "&keywords=" + search_query

        if candidate_data['FILTER-DATE-RANGE'] != "any":
            target_url += "&f_TPR=" + {"24h": "r86400", "week": "r604800", "month": "r2592000"}[candidate_data['FILTER-DATE-RANGE']]

        sb.goto(target_url)
        soundboard.whenSwitchingPages()
        sb.wait_for_ready_state_complete()


        # Reject cookies if asked
        try:
            sb.click("button.artdeco-global-alert__action[data-test-global-alert-action='1']", timeout=1)
            print("REJECTING COOKIES")
            sb.wait_for_ready_state_complete()
        except NoSuchElementException:
            pass


        # Scrape job postings
        print("SCRAPING JOBS FOR CURRENT QUERY")

        while True:
            # Filter unseen jobs
            job_list_elements = sb.find_elements("#main div.scaffold-layout__list li.scaffold-layout__list-item")
            job_ids_unf = list(map(lambda el : el.get_attribute("data-occludable-job-id"), job_list_elements))
            job_ids = idrec.filter_new_ids(job_ids_unf)
            print(f"FILTERED OUT {len(job_ids_unf) - len(job_ids)} IDS, {len(job_ids)} REMAIN")


            for _id in job_ids:
                print(f"{Fore.YELLOW}CLICKING ON JOB {_id}{Style.RESET_ALL}")
                sb.click(f"#main li[data-occludable-job-id='{_id}']")
                simulate_idle_wait(sb)

                role_name = sb.get_text("div.job-details-jobs-unified-top-card__job-title a")
                role_url = sb.get_element("div.job-details-jobs-unified-top-card__job-title a").get_attribute("href")
                role_url = "www.linkedin.com/" + role_url[role_url.find("jobs"):].split("?", 1)[0]

                publisher_name = sb.get_text("div.job-details-jobs-unified-top-card__company-name")
                role_desc = sb.get_text("#job-details p")

                print(f"ROLE: {role_name} BY {publisher_name}")
                jprocessor.process_role(role_name, publisher_name, role_desc, role_url)
                sb.sleep(0.4)

                idrec.record_new_id(_id)
                print("")


            # Try next page
            print(f"{Fore.YELLOW}PAGE DONE, SWITCHING PAGES{Style.RESET_ALL}")
            sb.scroll_to_bottom()

            try:
                sb.click("#jobs-search-results-footer button.jobs-search-pagination__button--next", timeout=3)
            except NoSuchElementException:
                break

            soundboard.whenSwitchingPages()
            sb.sleep(0.4)
            simulate_idle_wait(sb)

            print("")


        # Generate broader query with AI
        print("FINISHED SCRAPING FOR THIS QUERY, BROADENING THE SEARCH")
        search_query = clankerlib.broaden_query(search_query)

        print("")