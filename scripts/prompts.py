from pathlib import Path


# ====================================================================================================
#  AI prompt builder
# ====================================================================================================


PROMPT_DIR = Path("prompts")

class Prompts:
    @classmethod
    def new(cls):
        instance = cls()
        instance.prompt_parts = []
        return instance

    def add_from_file(self, name):
        prompt_text = (PROMPT_DIR / (name + ".txt")).read_text(encoding="utf-8")
        self.prompt_parts.append(prompt_text)
        return self

    def add_reqs(self):
        self.prompt_parts.append("ADDITIONAL JOB REQUIREMENTS:")
        self.prompt_parts.append(Path("job_reqs.txt").read_text(encoding="utf-8"))
        return self

    def add_profile(self):
        self.prompt_parts.append("MY CANDIDATE PROFILE:")
        self.prompt_parts.append(Path("my_profile.txt").read_text(encoding="utf-8"))
        return self

    def add_role_desc(self, desc):
        self.prompt_parts.append("ROLE DESCRIPTION:")
        self.prompt_parts.append(desc)
        return self

    def build(self):
        return "\n".join(self.prompt_parts)