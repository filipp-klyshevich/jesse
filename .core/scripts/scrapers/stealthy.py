from concurrent.futures import wait
import random
from time import monotonic



class Stealthy:
    def __init__(self, executor, context):
        self.executor = executor
        self.context = context



    def simulate_human(self):
        """actions = [
            self.context.scraper.random_click,
            self.context.scraper.accidental_scroll
        ]

        action = actions[random.randint(0, len(actions))]

        action()"""

        print("EXECUTING RANDOM STEALTHY FUNCTION")



    def run_while_waiting(self, func, *args, **kwargs):
        future = self.executor.submit(func, *args, **kwargs)
        next_tick = monotonic() + 1
        is_broken = False

        while not future.done():
            wait((future,), timeout=random.randint(2, 5))

            if future.done():
                break

            if not is_broken and self.context.still_running() and monotonic() >= next_tick:
                try:
                    self.simulate_human()

                except Exception as e:
                    self.context.logger.interruption(f"Stealthy activity failed with {e}, temporarily disabling it")
                    is_broken = True

                next_tick = monotonic() + 1

        return future.result()