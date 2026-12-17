from concurrent.futures import wait
from time import monotonic


class WorkerThreadManager:
    def __init__(self, executor, context):
        self.executor = executor
        self.context = context


    def run(self, func, /, *args, is_stealthy=False, **kwargs):
        future = self.executor.submit(func, *args, **kwargs)
        next_tick = monotonic() + 1

        while not future.done():
            wait((future,), timeout=0.25)

            if future.done():
                break

            if is_stealthy and self.context.still_running() and monotonic() >= next_tick:
                try:
                    self.context.stealthy.simulate_human()

                except Exception as e:
                    self.context.logger.interruption(f"Stealthy activity failed with {e}, temporarily disabling it")
                    is_stealthy = False

                next_tick = monotonic() + 1

        return future.result()