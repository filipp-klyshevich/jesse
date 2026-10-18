import os

from seleniumbase import SB
from seleniumbase.common.exceptions import NoSuchElementException

import ai.clankerlib as clankerlib
from misc.scraped_job import ScrapedJob


class LinkedInScraper:
    def __enter__(self):
        self.sb_context = SB(uc=True, test=True)
        self.sb = self.sb_context.__enter__() # Because this method may not return self

        self.sb.activate_cdp_mode()

        return self


    def __exit__(self, exc_type, exc_value, traceback):
        self.sb_context.__exit__(exc_type, exc_value, traceback)


    def get_website_name(self):
        return "linkedin"


    def login(self, context):
        context.logger.plain("Logging in to LinkedIn...")

        start_url = "www.linkedin.com/jobs/"
        self.sb.goto(start_url)
        self.sb.wait_for_ready_state_complete()

        self.sb.type("#session_key", os.getenv("LD_LOGIN"))
        self.sb.type("#session_password", os.getenv("LD_PASSWORD") + "\n")
        self.sb.wait_for_ready_state_complete()

        self.solve_if_captcha(start_url, context.logger)

        context.logger.success("Loging successful")


    def solve_if_captcha(self, destination_url, logger):
        self.sb.sleep(1) # loading grace

        if destination_url not in self.sb.get_current_url():
            logger.interruption("Captcha encountered, awaiting manual solve")

            for i in range(120): # waiting up to 120s
                self.sb.sleep(1)

                if destination_url in self.sb.get_current_url():
                    self.sb.wait_for_ready_state_complete()
                    break
            else:
                raise TimeoutException("Captcha not passed")


    def apply_new_query(self, boolean_search, location_data, context):
        context.logger.plain("Building and applying a new query")

        candidate_profile = context.candidate_profile

        # Building and opening a new search URL
        target_url = "www.linkedin.com/jobs/search/?origin=CLASSIC_SEARCH_MODE_FROM_SEMANTIC"
        target_url += "&geoId=" + location_data.get("GEO-ID")
        target_url += "&f_WT=" + "%2C".join(location_data.get("WORK-MODES"))
        target_url += "&f_E=" + "%2C".join(candidate_profile.get_static_data("FILTER-EXP-LEVELS"))
        target_url += "&keywords=" + boolean_search

        if candidate_profile.get_static_data('FILTER-DATE-RANGE') != "any":
            target_url += "&f_TPR=" + {"24h": "r86400", "week": "r604800", "month": "r2592000"}[candidate_profile.get_static_data('FILTER-DATE-RANGE')]
            
        self.sb.goto(target_url)
        self.sb.wait_for_ready_state_complete()


    def scrape_job_ids(self, context):
        job_list_elements = self.sb.find_elements("#main div.scaffold-layout__list li.scaffold-layout__list-item")
        job_ids = list(map(lambda el : el.get_attribute("data-occludable-job-id"), job_list_elements))

        context.logger.plain(f"Scraped {len(job_ids)} job ids")

        return job_ids


    def scrape_preview_for(self, job_id, context):
        self.sb.scroll_into_view(f"#main li[data-occludable-job-id='{job_id}']")

        title = self.sb.get_text(f"#main li[data-occludable-job-id='{job_id}'] div.artdeco-entity-lockup__title a strong")
        publisher = self.sb.get_text(f"#main li[data-occludable-job-id='{job_id}'] div.artdeco-entity-lockup__subtitle span")
        url = f"www.linkedin.com/jobs/view/{job_id}/"

        context.logger.plain(f"Scraped preview for {title} by {publisher}")

        return ScrapedJob(job_id, self.get_website_name(), title, publisher, url)


    def scrape_details_for(self, job_preview, context):
        context.logger.plain(f"Scraping details...")
        self.sb.scroll_into_view(f"#main li[data-occludable-job-id='{job_preview.job_id}']")

        self.sb.click(f"#main li[data-occludable-job-id='{job_preview.job_id}']")
        self.sb.wait_for_ready_state_complete()

        title = self.sb.get_text("div.job-details-jobs-unified-top-card__job-title a")
        publisher = self.sb.get_text("div.job-details-jobs-unified-top-card__company-name a")
        desc = self.sb.get_text("#job-details p")

        context.logger.plain(f"Scraped details for {title} by {publisher}")

        return ScrapedJob(job_preview.job_id, self.get_website_name(), title, publisher, job_preview.url, desc)


    def try_next_page(self, context):
        context.logger.plain(f"Going to the next page...")
        self.sb.scroll_to_bottom()

        try:
            self.sb.click("#jobs-search-results-footer button.jobs-search-pagination__button--next", timeout=3)
        except NoSuchElementException:
            context.logger.failure("Next page is not found")
            return False

        self.sb.wait_for_ready_state_complete()
        return True