import sqlite3


class DatabaseManager:
	def __init__(self, candidate_name):
		self.candidate_name = candidate_name
		self.candConn = sqlite3.connect(f"users/{candidate_name}/recorded_jobs.db")

		print(f"DATABASE CONNECTION ESTABLISHED FOR {candidate_name}")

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


	def filter_seen_ids(self, job_ids, website):
		cursor = self.candConn.execute(f"""
			SELECT job_id
			FROM jobs
			WHERE website = ?
			AND job_id IN ({','.join('?' * len(job_ids))})
			""",
			(website, *job_ids)
		)

		seen_ids = {row[0] for row in cursor.fetchall()}

		remaining = [j for j in job_ids if j not in seen_ids]
		filtered_out = [j for j in job_ids if j in seen_ids]

		return remaining, filtered_out


	def terminate(self):
		print(f"CLOSING DATABASES")
		self.candConn.close()