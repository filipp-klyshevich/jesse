import json
from pathlib import Path
import sys


class CandidateProfile:
    def __init__(self, candidate_name, logger):
        self.user_path = (Path("users") / candidate_name).resolve()
        self.config_path = self.user_path / "config"

        if not self.user_path.is_dir() or not self.config_path.is_dir():
            raise ValueException(f"Missing main folder or config folder for a user {candidate_name}")

        try:
            self.static_data = json.loads((self.config_path / "candidate_static_data.json").read_text(encoding="utf-8"))
            self.experience = (self.config_path / "candidate_exp.txt").read_text(encoding="utf-8")
            self.reqs = (self.config_path / "candidate_reqs.txt").read_text(encoding="utf-8")
        except FileNotFoundError:
            logger.interruption(f"User {candidate_name} is missing some of their config files")
            raise

        self.aux_path = self.user_path / "latex_aux"
        self.aux_path.mkdir(parents=True, exist_ok=True)


    def get_user_folder(self):
        return self.user_path


    def get_aux_folder(self):
        return self.aux_path


    def get_static_data(self, key):
        return self.static_data.get(key)


    def get_full_static_data(self):
        return self.static_data


    def should_generate_cover(self):
        return self.get_static_data("SHOULD-GENERATE-COVER") == 1
    

    def get_experience(self):
        return f"Candidate experience:\n{self.experience}"


    def get_reqs(self):
        return self.reqs