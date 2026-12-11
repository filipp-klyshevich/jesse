from enum import IntFlag


class JobMode(IntFlag):
    UNKNOWN = 0
    ON_SITE = 1
    HYBRID = 2
    REMOTE = 4


WORK_MODE_MAPPING = {
    "On-site": JobMode.ON_SITE,
    "Hybrid": JobMode.HYBRID,
    "Remote": JobMode.REMOTE,
}


def encode_work_modes(modes: list[str]) -> int:
    result = JobMode.UNKNOWN

    for mode in modes:
        result |= WORK_MODE_MAPPING[mode.capitalize()]

    return int(result)


def decode_work_modes(modes: int) -> list[str]:
    return [name for name, flag in WORK_MODE_MAPPING.items() if modes & flag]