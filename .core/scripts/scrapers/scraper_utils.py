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
    return wait_until(lambda: execute_js(sb, 'return document.readyState === "complete";'), timeout=timeout)