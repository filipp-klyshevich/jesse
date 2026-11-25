from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class ScrapedJob:
	job_id: str
	website: str
	title: str
	publisher: str
	url: str
	location: str | None = None
	modes: int = 0
	desc: str | None = None


	def normalized_title(self):
		return self.__normalize(self.title)


	def normalized_publisher(self):
		return self.__normalize(self.publisher)


	def __normalize(self, text):
		text = unicodedata.normalize("NFKC", text)
		text = text.lower()
		text = re.sub(r"[^\w\s]", "", text)
		text = re.sub(r"\s+", "", text)

		return text


	def pack_tuple(self, first_n_fields=8):
		data = (self.job_id, self.website, self.title, self.publisher, self.url, self.location, self.modes, self.desc)
		return data[:first_n_fields]
