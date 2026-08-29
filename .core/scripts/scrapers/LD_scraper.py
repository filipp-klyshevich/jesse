import os

from seleniumbase import SB


class LinkedInScraper:
    def __enter__(self):
        self.sb_context = SB(uc=True, test=True)
        self.sb = self.sb_context.__enter__() # Because this method may not return self

        self.sb.activate_cdp_mode()

        return self


    def __exit__(self, exc_type, exc_value, traceback):
        self.sb_context.__exit__(exc_type, exc_value, traceback)


    def login(self):
        start_url = "www.linkedin.com/jobs/"
        self.sb.goto(start_url)
        self.sb.wait_for_ready_state_complete()

        self.sb.type("#session_key", os.getenv("LD_LOGIN"))
        self.sb.type("#session_password", os.getenv("LD_PASSWORD") + "\n")
        self.sb.wait_for_ready_state_complete()

        self.solve_if_captcha(start_url)


    def solve_if_captcha(self, destination_url):
        self.sb.sleep(1) # loading grace

        if destination_url not in self.sb.get_current_url():
            print("CAPTCHA ENCOUNTERED, REQUESTING MANUAL SOLVE")

            for i in range(120): # waiting up to 120s
                self.sb.sleep(1)

                if destination_url in self.sb.get_current_url():
                    self.sb.wait_for_ready_state_complete()
                    break
            else:
                raise TimeoutException("Captcha not passed")


    def load_jobs_for(self, candidate_profile, updated_query):
        # Building and opening a new search URL
        target_url = "www.linkedin.com/jobs/search/?origin=CLASSIC_SEARCH_MODE_FROM_SEMANTIC"
        target_url += "&geoId=" + candidate_profile.get_static_data('FILTER-GEO-ID')
        target_url += "&f_E=" + "%2C".join(candidate_profile.get_static_data("FILTER-EXP-LEVELS"))
        target_url += "&f_WT=" + "%2C".join(candidate_profile.get_static_data("FILTER-WORK-MODES"))
        target_url += "&keywords=" + updated_query

        if candidate_profile.get_static_data('FILTER-DATE-RANGE') != "any":
            target_url += "&f_TPR=" + {"24h": "r86400", "week": "r604800", "month": "r2592000"}[candidate_data['FILTER-DATE-RANGE']]
            
        self.sb.goto(target_url)
        sb.wait_for_ready_state_complete()