from dataclasses import dataclass

@dataclass
class ScrapedJob:
	posting_id: str
	title: str
	publisher: str
	url: str
	description: str | None = None