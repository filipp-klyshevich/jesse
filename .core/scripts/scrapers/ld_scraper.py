import os
import re
import time

from seleniumbase import SB
from seleniumbase.common.exceptions import TimeoutException

from misc.job_mode_bm import encode_work_modes
from misc.scraped_job import ScrapedJob
from scrapers.scraper_utils import execute_js, wait_until, wait_for_page_load



class LinkedInScraper:
    JOB_CARDS_SEL = "#workspace div[componentkey='SearchResultsMainContent'] div[role='button'][componentkey^='job-card-component-ref']"
    DETAIL_PANEL_SEL = "div[data-sdui-screen*='SemanticJobDetails']"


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
        self.sb.type("#session_key", os.getenv("LD_LOGIN"))
        self.sb.type("#session_password", os.getenv("LD_PASSWORD") + "\n")
        wait_for_page_load(self.sb)

        self.solve_if_captcha(start_url, context.logger)

        context.logger.success("Login successful")



    def solve_if_captcha(self, destination_url, logger):
        self.sb.sleep(1) # loading grace

        if destination_url not in self.sb.get_current_url():
            logger.eyesore("Possible captcha encountered, awaiting manual intervention")

            for i in range(120): # waiting up to 120s
                self.sb.sleep(1)

                if destination_url in self.sb.get_current_url():
                    wait_for_page_load(self.sb)
                    break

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
        wait_for_page_load(self.sb)
        self.sb.sleep(2)



    def _retrieve_ids(self):
        return execute_js(self.sb, r"""
            return Array.from(document.querySelectorAll(selector))
                .map(el => el.getAttribute("componentkey")?.match(/(\d+)$/)?.[1])
                .filter(Boolean);
            """, selector=self.JOB_CARDS_SEL)



    def scrape_job_ids(self, context):
        job_ids = wait_until(self._retrieve_ids, timeout=20)

        if not job_ids:
            context.logger.interruption("No job cards found, something is wrong; stopping session...")
            context.stop_event.set()
            return []

        job_ids = list(dict.fromkeys(job_ids))
        context.logger.plain(f"Scraped {len(job_ids)} job ids")
        return job_ids



    def scrape_preview_for(self, job_id, context):
        selector = f"{self.JOB_CARDS_SEL}[componentkey='job-card-component-ref-{job_id}']"

        def read_preview():
            return execute_js(self.sb, """
                const card = document.querySelector(selector);
                if (!card) return null;

                card.scrollIntoView({block: "nearest"});

                const title = card.querySelector("figure + div > div > div > div > div:nth-child(1) > p > span[aria-hidden='true']")?.textContent.trim();
                const publisher = card.querySelector("figure + div > div > div > div > div:nth-child(2) > p")?.textContent.trim();
                const location = card.querySelector("figure + div > div > div > div > p")?.textContent.trim();

                return title && publisher ? {title, publisher, location} : null;
            """, selector=selector)

        result = wait_until(read_preview, timeout=3)

        if not result:
            context.logger.interruption(f"Failed to scrape preview for {job_id}")
            return None

        context.logger.plain(f"Scraped preview: {result['title']} by {result['publisher']}, location: {result['location']}")


        # Parsing other data
        location = re.sub(r"\s*\((On-site|Hybrid|Remote)\)$", "", result['location']).strip() if result['location'] else None
        job_modes = re.findall(r"\((On-site|Hybrid|Remote)\)$", result['location'].strip()) if result['location'] else []
        encoded_modes = encode_work_modes(job_modes)
        url = f"https://www.linkedin.com/jobs/view/{job_id}/"

        context.logger.eyesore(f"Read location: {result['location']}")

        return ScrapedJob(job_id, self.get_website_name(), result["title"], result["publisher"], url, location, encoded_modes)



    def scrape_details_for(self, job_preview, context):
        context.logger.plain("Scraping details...")

        job_id = str(job_preview.job_id)
        card_sel = f"{self.JOB_CARDS_SEL}[componentkey='job-card-component-ref-{job_id}']"
        desc_sel = f"#JobDetailsPeopleWhoCanHelpSlot_{job_id} + div span"

        self.sb.cdp.click(card_sel, timeout=5)

        def read_details():
            return execute_js(self.sb, r"""
                const panel = document.querySelector(panelSelector);
                const linked_title = panel?.querySelector("p a[href*='/jobs/view/']");
                if (!linked_title || new URL(linked_title.href).pathname.split("/")[3] !== jobId) return null;

                const publisher = panel.querySelector("div:has(+ button[aria-label='More options']) figure + p")?.textContent.trim();
                const description = panel.querySelector(descSelector)?.textContent.trim();
                if (!publisher || !description) return null;

                const location = panel.querySelector("div:has(> button[aria-label='More options']) ~ p > span:nth-child(1)")?.textContent.trim();

                return {title: linked_title.textContent.trim(), publisher, description, location};
            """, panelSelector=self.DETAIL_PANEL_SEL, descSelector=desc_sel, jobId=job_id)

        result = wait_until(read_details, timeout=10)

        if not result:
            context.logger.interruption(f"Details for {job_id} did not load properly")
            return None


        # Expand description if a "more" button exists
        more_sel = f"{self.DETAIL_PANEL_SEL} {desc_sel} button"

        def expanded():
            updated = read_details()
            if updated and updated["description"] != result["description"]:
                return updated
            return None

        if self.sb.cdp.is_element_visible(more_sel):
            self.sb.cdp.click(more_sel, timeout=3)
            result = wait_until(expanded, timeout=3) or result


        context.logger.plain(f"Scraped details for {result['title']} by {result['publisher']}")
        context.logger.eyesore(f"Read location: {result['location']}")

        return ScrapedJob(
            job_id, self.get_website_name(), result["title"], result["publisher"], job_preview.url,
            result['location'] if result['location'] else job_preview.location, job_preview.modes,
            result["description"]
        )



    def try_next_page(self, context):
        context.logger.plain("Going to the next page...")

        self.sb.cdp.scroll_to_bottom()

        next_button = ("#workspace div[componentkey='SearchResultsMainContent'] button[data-testid='pagination-controls-next-button-visible']")
        previous_ids = self._retrieve_ids()

        try:
            self.sb.cdp.click(next_button, timeout=3)
        except Exception as e:
            context.logger.failure(f"Next page not found ({e.__class__.__name__})")
            return False

        def page_changed():
            ids = self._retrieve_ids()
            return bool(ids and ids != previous_ids)

        if not wait_until(page_changed, timeout=20):
            context.logger.interruption("Next page did not load, something is wrong; stopping session...")
            context.stop_event.set()
            return False

        wait_for_page_load(self.sb)

        return True