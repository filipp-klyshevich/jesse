from enum import IntFlag


class JobMode(IntFlag):
    UNKNOWN = 0
    ON_SITE = 1
    HYBRID = 2
    REMOTE = 4


def encode_work_modes(modes: list[str]) -> int:
    mapping = {
        "On-site": JobMode.ON_SITE,
        "Hybrid": JobMode.HYBRID,
        "Remote": JobMode.REMOTE,
    }

    result = JobMode.UNKNOWN

    for mode in modes:
        result |= mapping[mode]

    return int(result)