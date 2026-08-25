from seleniumbase import SB
from seleniumbase.common.exceptions import NoSuchElementException
from seleniumbase.common.exceptions import TimeoutException

import idrec
import jprocessor
import soundboard
from stealthy import simulate_idle_wait


ACC_LOGIN = "filipp.klyshevich@gmail.com"
ACC_PASSWORD = "Alwayssoaringforevertriumphant#"

START_URL = "www.linkedin.com/jobs/"
FULL_URL = "www.linkedin.com/jobs/search/?&geoId=105076658&origin=CLASSIC_SEARCH_MODE_FROM_SEMANTIC"


with SB(uc=True, test=True) as sb:
    # Linkedin login
    print("LOGGING IN")
    sb.activate_cdp_mode()
    sb.goto(START_URL)
    sb.type("#session_key", ACC_LOGIN)
    sb.type("#session_password", ACC_PASSWORD + "\n")
    soundboard.whenSwitchingPages()
    sb.wait_for_ready_state_complete()


    # Pause for captcha
    if START_URL not in sb.get_current_url():
        print("CAPTCHA ENCOUNTERED, PAUSING")
        soundboard.whenCaptcha()

        for i in range(60): # waiting 60s max
            sb.sleep(1)

            if START_URL in sb.get_current_url():
                sb.wait_for_ready_state_complete()
                break
        else:
            raise TimeoutException("Captcha not passed")

    
    # Classic search + geo
    print("SWITCHING TO CLASSIC SEARCH")
    sb.goto(FULL_URL)
    soundboard.whenSwitchingPages()
    sb.wait_for_ready_state_complete()


    # Experience filter
    print("APPLYING EXP FILTER")
    sb.click("#searchFilter_experience")

    max_experience = 3;
    for exp in range(1, max_experience + 1):
        sb.click(f"label[for='experience-{exp}']")

    print("EXP FILTER CONFIRMED")
    sb.click("#hoverable-outlet-experience-level-filter-value button.artdeco-button--primary")
    sb.sleep(1.5) # it's kinda unstable
    sb.wait_for_ready_state_complete()


    # Date posted filter
    print("APPLYING DATE FILTER")
    sb.click("#searchFilter_timePostedRange")

    time_range = "week"
    time_code = {"24h": "r86400", "week": "r604800", "month": "r2592000", "any": ""}[time_range]
    sb.click(f"label[for='timePostedRange-{time_code}']")

    print("DATE FILTER CONFIRMED")
    sb.click("#hoverable-outlet-date-posted-filter-value button.artdeco-button--primary")
    sb.sleep(1.5) # it's kinda unstable
    sb.wait_for_ready_state_complete()


    # Reject cookies
    try:
        sb.click("button.artdeco-global-alert__action[data-test-global-alert-action='1']", timeout=1)
        print("REJECTING COOKIES")
        sb.wait_for_ready_state_complete()
    except NoSuchElementException:
        pass


    # Scrape job postings
    print("JOB SCRAPING STARTS")
    while True:
        # Filter unseen jobs
        print("NEW PAGE, FILTERING IDS")
        job_list_elements = sb.find_elements("#main div.scaffold-layout__list li.scaffold-layout__list-item")
        job_ids_unf = list(map(lambda el : el.get_attribute("data-occludable-job-id"), job_list_elements))
        job_ids = idrec.filter_new_ids(job_ids_unf, idrec.load_seen_ids())
        print(f"FILTERED OUT {len(job_ids_unf) - len(job_ids)} IDS, {len(job_ids)} REMAIN")


        for _id in job_ids:
            print(f"CLICKING ON JOB {_id}")
            sb.click(f"#main li[data-occludable-job-id='{_id}']")
            simulate_idle_wait(sb)

            role_name = sb.get_text("div.job-details-jobs-unified-top-card__job-title a")
            role_url = sb.get_element("div.job-details-jobs-unified-top-card__job-title a").get_attribute("href")
            role_url = "www.linkedin.com/" + role_url[role_url.find("jobs"):].split("?", 1)[0]

            publisher_name = sb.get_text("div.job-details-jobs-unified-top-card__company-name")
            role_desc = sb.get_text("#job-details p")

            print(f"PROCESSING ROLE: {role_name} BY {publisher_name}")
            jprocessor.process_role(role_name, publisher_name, role_desc, role_url)

            idrec.record_new_id(_id)


        # Next page
        print("PAGE DONE, SWITCHING PAGES")
        sb.scroll_to_bottom()
        sb.click("#jobs-search-results-footer button.jobs-search-pagination__button--next")
        soundboard.whenSwitchingPages()
        sb.sleep(0.5)
        simulate_idle_wait(sb)