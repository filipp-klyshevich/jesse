from pathlib import Path


# ====================================================================================================
#  Methods for recording seen jobs
# ====================================================================================================


SEEN_IDS = Path("recorded_job_ids.txt")


def load_seen_ids():
    SEEN_IDS.touch(exist_ok=True)

    with SEEN_IDS.open("r", encoding="utf-8") as file:
        return {line.strip() for line in file if line.strip()}


def filter_new_ids(job_ids):
    seen_ids = load_seen_ids()
    return [_id for _id in job_ids if _id not in seen_ids]


def record_new_id(job_id):
    with SEEN_IDS.open("a", encoding="utf-8") as file:
        file.write(f"{job_id}\n")