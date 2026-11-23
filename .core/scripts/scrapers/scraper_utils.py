import json
import time


def execute_js(sb, code, **values):
    variables = "\n".join(
        f"const {key} = {json.dumps(value)};"
        for key, value in values.items()
    )

    return sb.cdp.evaluate(f"(() => {{ {variables}\n{code} }})()")


def wait_until(callback, timeout=10):
    deadline = time.monotonic() + timeout

    while True:
        result = callback()
        if result:
            return result

        if time.monotonic() >= deadline:
            return None

        time.sleep(0.25)