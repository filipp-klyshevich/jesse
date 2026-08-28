from pathlib import Path

import datagrabber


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

    def add_literal(self, text):
        self.prompt_parts.append(text)
        return self

    def add_from_file(self, name):
        prompt_text = (PROMPT_DIR / (name + ".txt")).read_text(encoding="utf-8")
        self.prompt_parts.append(prompt_text)
        return self

    def add_candidate_exp(self):
        self.prompt_parts.append("Below is my candidate profile:")
        self.prompt_parts.append(datagrabber.candidate_exp())
        return self

    def add_role_desc(self, desc):
        self.prompt_parts.append("Below is the role description:")
        self.prompt_parts.append(desc)
        return self

    def build(self):
        return "\n".join(self.prompt_parts)