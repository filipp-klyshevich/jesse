import json
import time


def execute_js(sb, code, **values):
    variables = "\n".join(
        f"const {key} = {json.dumps(value)};"
        for key, value in values.items()
    )

    return sb.cdp.evaluate(f"(() => {{\n{variables}\n{code}\n}})()")



def wait_until(callback, timeout=10):
    deadline = time.monotonic() + timeout

    while True:
        result = callback()
        if result:
            return result

        if time.monotonic() >= deadline:
            return None

        time.sleep(0.25)



def wait_for_page_load(sb, timeout=20):
    sb.sleep(0.3) # loading grace
    return wait_until(lambda: execute_js(sb, 'return document.readyState === "complete";'), timeout=timeout)



def click_and_wait(sb, selector, condition, logger, attempts=3, timeout=5):
    for attempt in range(attempts):
        prev_result = condition() # in case prev attempt succeeded after a delay

        if prev_result:
            return prev_result

        try:
            execute_js(sb, """
                const el = document.querySelector(selector);
                if (el) {
                    el.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
                }
            """, selector=selector)

            time.sleep(0.3) # loading grace

            sb.cdp.click(selector, timeout=3, scroll=False)

        except Exception as e:
            logger.interruption(f"Attempted click raised {type(e).__name__}")
            logger.write_log(str(e))

        result = wait_until(condition, timeout=timeout)

        if result:
            return result

        logger.interruption(f"Click failed {', retrying...' if attempt + 1 < attempts else ' after multiple attempts'}")

    return None