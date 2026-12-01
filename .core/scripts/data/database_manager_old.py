import sqlite3

from tabulate import tabulate


class DatabaseManager:
	def __init__(self, candidate_name, logger):
		self.logger = logger
		self.candidate_name = candidate_name
		self.candConn = sqlite3.connect(f"users/{candidate_name}/recorded_jobs.db")

		self.logger.plain(f"Database connection established for {candidate_name}")

		self.create_tables()


	def create_tables(self):
		self.candConn.execute("""
			CREATE TABLE IF NOT EXISTS jobs(
				job_id TEXT NOT NULL,
				website TEXT NOT NULL,

				title TEXT NOT NULL,
				publisher TEXT NOT NULL,
				url TEXT NOT NULL,

				normalized_title TEXT NOT NULL,
				normalized_publisher TEXT NOT NULL,

				location TEXT,
				work_modes INTEGER NOT NULL DEFAULT 0,

				desc TEXT,
				
				discovered_at TEXT NOT NULL,
				verdict TEXT NOT NULL CHECK (verdict IN ("SUCCESS", "REJECT", "INVALID_LANG", "INVALID_LOC", "DUPLICATE", "BLACKLIST")),
				verdict_data TEXT,

				PRIMARY KEY (job_id, website)
			)
		""")

		self.candConn.commit()
		self.logger.plain("Table setup complete")


	def record_job(self, job, timestamp, verdict, verdict_data=None):
		self.logger.plain(f"Inserting job {job.title} by {job.publisher} with status {verdict}, timestamp: {timestamp}")

		self.candConn.execute("""
			INSERT INTO jobs (job_id, website, title, publisher, url, normalized_title, normalized_publisher, location, work_modes, desc, discovered_at, verdict, verdict_data)
			VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
			""",
			(job.job_id, job.website, job.title, job.publisher, job.url, job.normalized_title(), job.normalized_publisher(), job.location, job.modes, job.desc, timestamp, verdict, verdict_data)
		)

		self.candConn.commit()


	def run_select(self, select_query, params):
		self.logger.plain(f"Running the select query...")

		cursor = self.candConn.execute(select_query, params)
		selected_rows = cursor.fetchall()

		if selected_rows:
			self.logger.plain(f"Selected {len(selected_rows)} rows, preview:")
			self.logger.plain(tabulate(selected_rows[:3], tablefmt="plain"))
		else:
			self.logger.plain(f"No rows selected")

		return selected_rows


	def terminate(self):
		self.logger.plain(f"Closing all databases...")
		self.candConn.close()