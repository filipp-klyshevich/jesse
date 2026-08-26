import json
from pathlib import Path


def candidate_static_data():
    file_path = Path.cwd() / "candidate_static_data.json"

    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def candidate_exp():
    return (Path.cwd() / "candidate_exp.txt").read_text(encoding="utf-8")

def candidate_reqs():
    return (Path.cwd() / "candidate_reqs.txt").read_text(encoding="utf-8")