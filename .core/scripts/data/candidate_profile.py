import json
from pathlib import Path


class CandidateProfile:
    def __init__(self):
        file_path = Path("candidate_config")

        self.static_data = json.loads((file_path / "candidate_static_data.json").read_text(encoding="utf-8"))
        self.experience = (file_path / "candidate_exp.txt").read_text(encoding="utf-8")
        self.reqs = (file_path / "candidate_reqs.txt").read_text(encoding="utf-8")


    def get_static_data(self, key):
        return self.static_data.get(key)
    

    def get_experience(self):
        return self.experience


    def get_reqs(self):
        return self.reqs