from concurrent.futures import wait
import random
from time import monotonic



class Stealthy:
    def __init__(self, executor, context):
        self.executor = executor
        self.context = context

        self.cooldown = 5.0



    def simulate_human(self):
        """actions = [
            self.context.scraper.random_click,
            self.context.scraper.accidental_scroll
        ]

        action = random.choice(actions)

        action()"""

        self.context.logger.eyesore("SIMULATING HUMAN ACTION")



    def run_while_waiting(self, func, *args, **kwargs):
        future = self.executor.submit(func, *args, **kwargs)
        is_broken = False

        while not future.done():
            started = monotonic()
            wait((future,), timeout=0.25)
            self.cooldown -= monotonic() - started

            if future.done():
                break

            if not is_broken and self.context.still_running() and self.cooldown <= 0:
                try:
                    self.simulate_human()

                except Exception as e:
                    self.context.logger.interruption(f"Stealthy activity failed with {e}, temporarily disabling it")
                    is_broken = True

                self.cooldown = random.uniform(2, 5)

        return future.result()