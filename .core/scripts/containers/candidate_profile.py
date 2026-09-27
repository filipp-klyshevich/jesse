import json
from pathlib import Path
import sys

from misc.colorcoder import print_interruption


class CandidateProfile:
    def __init__(self, candidate_name):
        user_path = Path("users") / candidate_name

        if not user_path.is_dir():
            print_interruption(f"User {candidate_name} not found")
            sys.exit()

        config_path = user_path / "config"

        try:
            self.static_data = json.loads((config_path / "candidate_static_data.json").read_text(encoding="utf-8"))
            self.experience = (config_path / "candidate_exp.txt").read_text(encoding="utf-8")
            self.reqs = (config_path / "candidate_reqs.txt").read_text(encoding="utf-8")
        except FileNotFoundError:
            print_interruption(f"User {candidate_name} is missing some of their config files")
            sys.exit()

        Path("users/prev_user").write_text(candidate_name, encoding="utf-8")


    def get_static_data(self, key):
        return self.static_data.get(key)


    def get_full_static_data(self):
        return self.static_data
    

    def get_experience(self):
        return f"Candidate experience:\n{self.experience}"


    def get_reqs(self):
        return self.reqs