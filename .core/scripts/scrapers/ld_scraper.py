import json
import os
import re

from seleniumbase import SB
from selenium.common.exceptions import StaleElementReferenceException
from seleniumbase.common.exceptions import NoSuchElementException, TimeoutException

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

        context.logger.success("Login successful")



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
        exp_levels = candidate_profile.get_static_data("FILTER-EXP-LEVELS")
        empl_types = candidate_profile.get_static_data("FILTER-EMPL-TYPES")
        is_remote = location_data.get("REMOTE")
        internships_only = exp_levels == ["internship"]


        # Building query descriptors for LinkedIn AI search
        queryDescriptors = "remote%20" if is_remote else ""
        queryDescriptors += "internship%20" if internships_only else ""
        queryDescriptors += "part-time%20" if empl_types == ["part-time"] else "" 


        # Building the full search URL
        target_url = "www.linkedin.com/jobs/search/"
        target_url += "?geoId=" + location_data.get("GEO-ID")
        target_url += "&keywords=" + queryDescriptors + "jobs%20from%20these%20fields%3A%20" + boolean_search.replace('"', '%22')

        if candidate_profile.get_static_data('FILTER-DATE-RANGE') != "any":
            target_url += "&f_TPR=" + {"24h": "r86400", "week": "r604800", "month": "r2592000"}[candidate_profile.get_static_data('FILTER-DATE-RANGE')]


        # Special URL descriptors
        target_url += "&f_SAL=f_SA_id_226001%3A"

        if "internship" in exp_levels:
            target_url += "275001" + ("%2C" if not internships_only else "")

        # For internships-only cases, most descriptors are skipped
        if not internships_only:
            type_codes = {"full-time": "272015", "part-time": "273001"}
            target_url += "%2C".join([type_codes[type] for type in empl_types])

            exp_codes = {
                "internship": ["276001"],
                "junior": ["276001"],
                "middle": ["277001"],
                "senior": ["277001", "278001"],
                "director": ["278001", "272003", "279001"]
            }

            mapped_codes = {
                code
                for level in exp_levels
                for code in exp_codes[level]
            }

            target_url += "%24f_SA_id_227001%3A" + "%2C".join(mapped_codes)

        if is_remote:
            target_url += "%24f_SA_id_225001%3A272001"

        
        # Finally opening the URL            
        self.sb.goto(target_url)
        self.sb.sleep(2) # loading grace
        self.sb.wait_for_ready_state_complete()



    def scrape_job_ids(self, context):
        job_el_selector = "#workspace div[componentkey='SearchResultsMainContent'] div[role='button'][componentkey^='job-card-component-ref']"

        try:
            self.sb.wait_for_element(job_el_selector, timeout=20)
        except NoSuchElementException:
            context.logger.interruption("No list elements found, something is wrong; stopping the session...")
            context.stop_event.set()
            return []

        while True:
            try:
                job_list_elements = self.sb.find_elements(job_el_selector)
                job_ids = [re.search(r"\d+$", el.get_attribute("componentkey")).group() for el in job_list_elements]
                break # StaleElementException avoided
            except StaleElementReferenceException:
                context.logger.interruption(f"StaleElementException encountered")
                pass

        context.logger.plain(f"Scraped {len(job_ids)} job ids")

        return job_ids



    def scrape_preview_for(self, job_id, context):
        job_el_selector = f"#workspace div[componentkey='SearchResultsMainContent'] div[role='button'][componentkey='job-card-component-ref-{job_id}']"

        script = f"""
            (() => {{
                const card = document.querySelector({json.dumps(job_el_selector)});
                if (!card) return null;

                card.scrollIntoView({{ behavior: "instant", block: "nearest" }});

                const title = card.querySelector("figure + div > div > div > div > div:nth-child(1) > p > span[aria-hidden='true']");
                const publisher = card.querySelector("figure + div > div > div > div > div:nth-child(2) > p");
                if (!title || !publisher) return null;

                return {{ title: title.textContent.trim(), publisher: publisher.textContent.trim()}};
            }})()
        """

        for attempt in range(3):
            try:
                result = self.sb.cdp.evaluate(script)

                if result is None:
                    context.logger.interruption(f"Preview for job {job_id} couldn't be read by JavaScript")
                    time.sleep(0.5)
                    continue

                context.logger.plain(f"Scraped preview for {result['title']} by {result['publisher']}")

                url = f"https://www.linkedin.com/jobs/view/{job_id}/"
                return ScrapedJob(job_id, self.get_website_name(), result['title'], result['publisher'], url)

            except Exception as e:
                context.logger.interruption(f"Preview extraction failed for {job_id}: {e}")

            if attempt < 2:
                time.sleep(0.5)

    context.logger.failure(
        f"Failed to scrape preview for job {job_id}"
    )
    return None

        self.sb.scroll_into_view(job_el_selector)

        title = self.sb.get_text(job_el_selector + " figure + div > div > div > div > div:nth-child(1) > p > span[aria-hidden='true']").strip()
        publisher = self.sb.get_text(job_el_selector + " figure + div > div > div > div > div:nth-child(2) > p")
        url = f"www.linkedin.com/jobs/view/{job_id}/"

        context.logger.plain(f"Scraped preview for {title} by {publisher}")

        return ScrapedJob(job_id, self.get_website_name(), title, publisher, url)



    def scrape_details_for(self, job_preview, context):
        context.logger.plain(f"Scraping details...")
        job_id = job_preview.job_id

        self.sb.click(f"#workspace div[componentkey='SearchResultsMainContent'] div[role='button'][componentkey='job-card-component-ref-{job_id}']")
        self.sb.wait_for_ready_state_complete()

        title = self.sb.get_text("div[data-sdui-screen*='SemanticJobDetails'] p a[href*='linkedin.com/jobs/view/']")
        publisher = self.sb.get_text("div[data-sdui-screen*='SemanticJobDetails'] div:has(+ button[aria-label='More options']) figure + p")

        desc_selector = f"div[data-sdui-screen*='SemanticJobDetails'] #JobDetailsPeopleWhoCanHelpSlot_{job_id} + div span"

        # Clicking the "more" button to expand the desc
        try:
            self.sb.click(desc_selector + " button", timeout=3)
            self.sb.wait_for_ready_state_complete()
        except NoSuchElementException:
            pass

        desc = self.sb.get_text(desc_selector)

        context.logger.plain(f"Scraped details for {title} by {publisher}")

        return ScrapedJob(job_id, self.get_website_name(), title, publisher, job_preview.url, desc)



    def try_next_page(self, context):
        context.logger.plain(f"Going to the next page...")
        self.sb.scroll_to_bottom()

        try:
            self.sb.click("#workspace div[componentkey='SearchResultsMainContent'] button[data-testid=pagination-controls-next-button-visible]", timeout=3)
        except NoSuchElementException:
            context.logger.failure("Next page is not found")
            return False

        self.sb.wait_for_ready_state_complete()
        return True