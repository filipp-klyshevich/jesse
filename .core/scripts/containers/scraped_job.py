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


	def safe_title(self):
		return self.__sanitize_folder_name(self.title)


	def safe_publisher(self):
		return self.__sanitize_folder_name(self.publisher)


	def __sanitize_folder_name(self, text):
		text = "".join(c for c in text if c not in r'\/:*?%"<>|').strip() # remove prohibited symbols
		text = re.sub(r'\s+', ' ', text) # normalize whitespaces
		return text


	def pack_tuple(self, first_n_fields=6):
		data = (self.job_id, self.website, self.title, self.publisher, self.url, self.desc)
		return data[:first_n_fields]
