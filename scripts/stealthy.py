from seleniumbase import SB
import random

import soundboard


# ====================================================================================================
#  Util methods to avoid bot detection
# ====================================================================================================


def simulate_idle_wait(sb):
    soundboard.whenIdle()
    idle_cycles = random.randint(1, 3)

    for i in range(idle_cycles):
        sb.sleep(random.uniform(0.8, 1.2))

        match random.randint(1, 4):
            case 1:
                accidental_scroll(sb)
            case 2:
                slam_window(sb)
            case _:
                pass

        sb.wait_for_ready_state_complete()


def accidental_scroll(sb):
    print("IDLE: scrolling")
    scroll_cycles = random.randint(1, 3)
    scroll_length = random.randint(10, 20)

    for i in range(scroll_cycles):
        sb.cdp.scroll_down(scroll_length)
        sb.sleep(random.uniform(0.2, 0.3))

    sb.scroll_up(scroll_length * scroll_cycles - 10)


def slam_window(sb):
    print("IDLE: slamming the window")
    sb.cdp.minimize()
    sb.sleep(random.uniform(1, 2))
    sb.cdp.medimize()


# Temporarily unused
def distracted_by_tabs(sb):
    print("IDLE: switching tabs")

    if (len(sb.get_tabs()) < 2):
        sb.open_new_tab()
        sb.goto("en.wikipedia.org/wiki/Distraction")
    else:
        switch_to_tab("wikipedia.org", sb)

    sb.wait_for_ready_state_complete()
    sb.sleep(random.uniform(1, 2))
    switch_to_tab("linkedin.com", sb)


def switch_to_tab(target_url, sb):
    target_tab = None

    for tab in sb.get_tabs():
        if target_url in tab.url:
            target_tab = tab
            break

    sb.cdp.switch_to_tab(target_tab)