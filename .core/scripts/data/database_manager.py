import sqlite3


class DatabaseManager:
	def __init__(self, candidate_name):
		self.candidate_name = candidate_name
		self.candConn = sqlite3.connect(f"users/{candidate_name}/recorded_jobs.db")

		self.create_tables()


	def create_tables(self):
		self.candConn.execute("""
			CREATE TABLE IF NOT EXISTS jobs(
				job_id TEXT NOT NULL,
				website TEXT NOT NULL,
				title TEXT NOT NULL,
				publisher TEXT NOT NULL,
				desc TEXT,
				url TEXT NOT NULL,
				status TEXT NOT NULL CHECK (status IN ("SUCCESS", "DUPLICATE", "BLACKLIST", "REJECT")),
				status_details TEXT,
				discovery_dt TEXT NOT NULL,
				PRIMARY KEY (job_id, website)
			)
		""")

		self.candConn.commit()


	def close_connections(self):
		self.candConn.close()