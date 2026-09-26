from pathlib import Path


PROMPT_DIR = Path(".core/prompts")

class Prompts:
    @staticmethod
    def new(): # Made for clarity, works same as the constructor
        instance = Prompts()
        instance.prompt_parts = []
        return instance

    def add_literal(self, text):
        self.prompt_parts.append(text)
        return self

    def add_file_prompt(self, name):
        prompt_text = (PROMPT_DIR / (name + ".txt")).read_text(encoding="utf-8")
        self.prompt_parts.append(prompt_text)
        return self

    def substitute(self, code, param):
        self.prompt_parts = [part.replace(code, param) for part in self.prompt_parts]
        return self

    def build(self):
        return "\n".join(self.prompt_parts)