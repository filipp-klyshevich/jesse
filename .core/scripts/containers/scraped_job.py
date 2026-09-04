from dataclasses import dataclass
import re
import unicodedata

@dataclass
class ScrapedJob:
	posting_id: str
	title: str
	publisher: str
	url: str
	description: str | None = None


	def normalized_title(self):
		return self.__normalize(self.title)


	def normalized_publisher(self):
		return self.__normalize(self.title)


	def __normalize(self, text):
		text = unicodedata.normalize("NFKC", text)
		text = text.lower()
		text = re.sub(r"[^\w\s]", " ", text)
		text = re.sub(r"\s+", " ", text).strip()

		return text