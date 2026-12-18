import os
import random
import re
import time

from seleniumbase import SB
from seleniumbase.common.exceptions import TimeoutException
from urllib.parse import quote

from misc.job_mode_bm import encode_work_modes
from misc.scraped_job import ScrapedJob
from scrapers.scraper_utils import execute_js, wait_until, wait_for_page_load, click_and_wait



class LinkedInScraper:
    JOB_CARDS_SEL = "#workspace div[componentkey='SearchResultsMainContent'] div[role='button'][componentkey^='job-card-component-ref']"
    DETAIL_PANEL_SEL = "div[data-sdui-screen*='SemanticJobDetails']"

    START_URL = "www.linkedin.com/jobs/"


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
        
        for attempt in range(3):
            self.sb.goto(START_URL)
            wait_for_page_load(self.sb)

            if START_URL in self.sb.get_current_url():
                break  # indicates success
        else:
            raise TimeoutException(f"Failed to open LD's login page, stuck on {self.sb.get_current_url()}")

        self.sb.type("#session_key", os.getenv("LD_LOGIN"))
        self.sb.type("#session_password", os.getenv("LD_PASSWORD") + "\n")
        wait_for_page_load(self.sb)

        self.solve_if_captcha(START_URL, context.logger)

        context.logger.success("Login successful")



    def solve_if_captcha(self, destination_url, logger):
        if destination_url in self.sb.get_current_url():
            return

        logger.eyesore("Possible captcha encountered, awaiting manual intervention")

        for i in range(120): # waiting up to 120s
            self.sb.sleep(1)

            if destination_url in self.sb.get_current_url():
                wait_for_page_load(self.sb)
                return

        raise TimeoutException("Captcha not passed")



    def apply_new_query(self, boolean_search, location_data, context):
        context.logger.plain("Building and applying a new query")

        candidate_profile = context.candidate_profile
        exp_levels = candidate_profile.get_static_data("FILTER-EXP-LEVELS")
        empl_types = candidate_profile.get_static_data("FILTER-EMPL-TYPES")

        remote_only = location_data["MODES"] == ["remote"]
        part_time_only = empl_types == ["part-time"]
        internships_only = exp_levels == ["internship"]


        # Specific prompt directions for LD's AI search
        promptDirections = "remote%20" if remote_only else ""
        promptDirections += "part-time%20" if part_time_only else ""
        promptDirections += "internship%20" if internships_only else ""


        # Geo ID and keyword search query
        target_url = START_URL + "search/"
        target_url += "?geoId=" + location_data.get("GEO-ID")
        
        encoded_query = quote(boolean_search.replace('"', ''), safe="")
        target_url += "&keywords=" + promptDirections + "jobs%20from%20these%20fields%3A%20" + encoded_query


        # Search date range
        if candidate_profile.get_static_data('FILTER-DATE-RANGE') != "any":
            target_url += "&f_TPR=" + {"24h": "r86400", "week": "r604800", "month": "r2592000"}[candidate_profile.get_static_data('FILTER-DATE-RANGE')]


        # Work mode filters
        target_url += "&f_SAL=f_SA_id_225001%3A"

        work_mode_codes = {
            "on-site": "296001",
            "hybrid": "1621001",
            "remote": "272001" 
        }

        target_url += "%2C".join([work_mode_codes[mode.lower()] for mode in location_data["MODES"]])


        # Experience levels and employment types
        if internships_only:
            target_url += "%24f_SA_id_226001%3A275001"  # For internships-only cases, most parameters are skipped
        else:
            empl_type_codes = {"full-time": "272015", "part-time": "273001"}
            target_url += "%24f_SA_id_226001%3A" + "%2C".join([empl_type_codes[type.lower()] for type in empl_types])

            if "internship" in exp_levels:
                target_url += "%2C275001"

            exp_codes = {
                "internship": ["276001"],
                "junior": ["276001"],
                "middle": ["277001"],
                "senior": ["277001", "278001"],
                "director": ["278001", "272003", "279001"]
            }

            mapped_exp_codes = {
                code
                for level in exp_levels
                for code in exp_codes[level]
            }

            target_url += "%24f_SA_id_227001%3A" + "%2C".join(mapped_exp_codes)

        
        # Opening the completed URL            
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
                const location_mode = card.querySelector("figure + div > div > div > div > p")?.textContent.trim();

                return title && publisher ? {title, publisher, location_mode} : null;
            """, selector=selector)

        result = wait_until(read_preview, timeout=3)

        if not result:
            context.logger.interruption(f"Failed to scrape preview for {job_id}")
            return None

        context.logger.plain(f"Scraped preview: {result['title']} by {result['publisher']}, location: {result['location_mode']}")

        # Parsing other data
        location = re.sub(r"\s*\((On-site|Hybrid|Remote)\)$", "", result['location_mode']).strip() if result['location_mode'] else None
        job_modes = re.findall(r"\((On-site|Hybrid|Remote)\)$", result['location_mode'].strip()) if result['location_mode'] else []
        encoded_modes = encode_work_modes(job_modes)
        url = f"https://www.linkedin.com/jobs/view/{job_id}/"

        return ScrapedJob(job_id, self.get_website_name(), result["title"], result["publisher"], url, location, encoded_modes)



    def scrape_details_for(self, job_preview, context):
        context.logger.plain("Scraping details...")

        job_id = str(job_preview.job_id)
        card_sel = f"{self.JOB_CARDS_SEL}[componentkey='job-card-component-ref-{job_id}']"
        desc_sel = f"#JobDetailsPeopleWhoCanHelpSlot_{job_id} + div span"

        def read_details():
            return execute_js(self.sb, r"""
                const panel = document.querySelector(panelSelector);
                const linked_title = panel?.querySelector("p a[href*='/jobs/view/']");
                if (!linked_title || new URL(linked_title.href).pathname.split("/")[3] !== jobId) return null;

                const publisher = panel.querySelector("div:has(+ button[aria-label='More options']) figure + p")?.textContent.trim();
                const description = panel.querySelector(descSelector)?.textContent;
                if (!publisher || !description) return null;

                const location = panel.querySelector("div:has(> button[aria-label='More options']) ~ p > span:nth-child(1)")?.textContent.trim();

                return {title: linked_title.textContent.trim(), publisher, description, location};
            """, panelSelector=self.DETAIL_PANEL_SEL, descSelector=desc_sel, jobId=job_id)

        result = click_and_wait(self.sb, card_sel, read_details, context.logger)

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
            result = click_and_wait(self.sb, more_sel, expanded, context.logger, timeout=3) or result


        context.logger.plain(f"Scraped details for {result['title']} by {result['publisher']}")
        context.logger.plain(f"Full location: {result['location']}")

        return ScrapedJob(
            job_id, self.get_website_name(), result["title"], result["publisher"], job_preview.url,
            result['location'] if result['location'] else job_preview.location, job_preview.modes,
            result["description"].strip()
        )



    def random_click(self, context):
        if START_URL in self.sb.get_current_url():
            return False

        # Safe means not leading to other pages
        safe_elements = {
            f"{self.DETAIL_PANEL_SEL} button[aria-label='More options']:has(> span)": "More job options",
            "#msg-overlay > div > header div:has(> #msg-overlay-list-bubble-header__button)": "Expand chats",
            "nav > ul > li > button[aria-label='More']:has(svg#bars-outline-medium)": "More tabs"
        }

        visible_elements = [ sel for sel in safe_elements.keys() if self.sb.cdp.is_element_visible(sel) ]

        if not visible_elements:
            return False

        selector = random.choice(visible_elements)
        context.logger.eyesore(f"Clicking element '{safe_elements[selector]}'")

        try:
            self.sb.cdp.click(selector, timeout=1, scroll=False)
        except Exception as e:
            context.logger.interruption(f"Failed to click element '{safe_elements[selector]}' with {e}")
            return False

        return True



    def accidental_scroll(self, context):
        if START_URL in self.sb.get_current_url():
            return False

        selector = "#workspace div[componentkey='SearchResultsMainContent']"
        amount = random.choice((-50, 50))

        context.logger.eyesore(f"Scrolling page by {amount}")

        return execute_js(self.sb, """
            const el = document.querySelector(selector);
            if (!el) return false;

            const previous = el.scrollTop;
            el.scrollBy({ top: amount, behavior: "smooth" });
            return el.scrollTop !== previous;
        """, selector=selector, amount=amount)



    def try_next_page(self, context):
        context.logger.plain("Going to the next page...")

        self.sb.cdp.scroll_to_bottom()

        next_button = ("#workspace div[componentkey='SearchResultsMainContent'] button[data-testid='pagination-controls-next-button-visible']")
        previous_ids = set(self._retrieve_ids() or [])

        def find_next_button():
            return execute_js(self.sb, """
                const btn = document.querySelector(selector);
                return btn ? !btn.disabled : false;
        """, selector=next_button)

        next_button_exists = wait_until(find_next_button, timeout=5)

        if not next_button_exists:
            context.logger.failure(f"Next page button not found")
            return False


        def page_changed():
            ids = set(self._retrieve_ids() or [])
            return bool(ids and ids != previous_ids)

        result = click_and_wait(self.sb, next_button, page_changed, context.logger, timeout=10)

        if not result:
            raise RuntimeError("Next page could not be opened after multiple attempts")

        wait_for_page_load(self.sb)

        return True