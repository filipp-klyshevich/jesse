from dataclasses import dataclass
import re
import unicodedata

@dataclass
class ScrapedJob:
	job_id: str
	title: str
	publisher: str
	url: str
	desc: str | None = None


	@staticmethod
	def from_row(sql_row):
		return ScrapedJob(sql_row[0], sql_row[1], sql_row[2], sql_row[3], sql_row[4])


	def normalized_title(self):
		return self.__normalize(self.title)


	def normalized_publisher(self):
		return self.__normalize(self.publisher)


	def __normalize(self, text):
		text = unicodedata.normalize("NFKC", text)
		text = text.lower()
		text = re.sub(r"[^\w\s]", " ", text)
		text = re.sub(r"\s+", " ", text).strip()

		return text