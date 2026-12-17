import random


class Stealthy:
    def __init__(self, scraper):
        self.scraper = scraper


    def click_random_element(self):
        print("CLICKING RANDOM ELEMENT")


    def scroll_container(self):
        print("SCROLLING A CONTAINER OR PAGE")


    def simulate_human(self):
        actions = [
            self.click_random_element,
            self.scroll_container
        ]

        action = actions[random.randint(0, len(actions))]

        action()