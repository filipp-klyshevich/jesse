import sqlite3

from tabulate import tabulate

from misc.timemaster import past_date_time, curr_date_time


class DatabaseManager:
	def __init__(self, candidate_name):
		self.candidate_name = candidate_name
		self.candConn = sqlite3.connect(f"users/{candidate_name}/recorded_jobs.db")

		print(f"Database connection established for {candidate_name}")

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

				desc TEXT,
				
				discovered_at TEXT NOT NULL,
				status TEXT NOT NULL CHECK (status IN ("SUCCESS", "DUPLICATE", "BLACKLIST", "REJECT")),
				status_details TEXT,

				PRIMARY KEY (job_id, website)
			)
		""")

		self.candConn.commit()
		print("Database table setup complete")


	def record_jobs(self, scraped_jobs, website, timestamp, status, status_details=None):
		print(f"Inserting {len(scraped_jobs)} job records from {website}, timestamp: {timestamp}")

		for job in scraped_jobs:
			self.candConn.execute("""
				INSERT INTO jobs (job_id, website, title, publisher, url, normalized_title, normalized_publisher, desc, discovered_at, status, status_details)
				VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
				""",
				(job.job_id, website, job.title, job.publisher, job.url, job.normalized_title(), job.normalized_publisher(), job.desc, timestamp, status, status_details)
			)

			self.candConn.commit()
			print(f"Recorded job {job.title} ({job.job_id}) by {job.publisher} with status {status}")


	# The master method for perfoming custom select by other methods
	def __select_where_master(self, initial_where, initial_args, *select_columns: str, **column_values_pairs: list[str]):
		print(f"Performing SQL select; target columns: {', '.join(select_columns)}")

		where_clauses = initial_where
		subst_args = initial_args

		for column, values in column_values_pairs.items():
			args_placeholder = ", ".join("?" * len(values))
			where_clauses.append(f"{column} IN ({args_placeholder})")
			subst_args.extend(values)

		sql_query = f"SELECT {', '.join(select_columns)} FROM jobs"

		if where_clauses:
			full_where = " AND ".join(where_clauses)
			print(f"Conditions for select: {full_where}")
			sql_query += " WHERE " + full_where

		cursor = self.candConn.execute(sql_query, subst_args)
		selected_rows = cursor.fetchall()

		print(f"Selected {len(selected_rows)} rows" + ", preview:" if selected_rows else "")
		print(tabulate(selected_rows[:3], tablefmt="plain"))

		return selected_rows


	def select_rows_where(self, *select_columns: str, **column_values_pairs: list[str]):
		return self.__select_where_master(
			[],
			[],
			*select_columns,
			**column_values_pairs
		)


	def select_recent_rows_where(self, days_period: int, *select_columns: str, **column_values_pairs: list[str]):
		past_date = past_date_time(days_period)
		print(f"Only for rows from the last {days_period} days (since {past_date}):")

		return self.__select_where_master(
			["discovered_at >= ?"],
			[past_date],
			*select_columns,
			**column_values_pairs
		)


	def terminate(self):
		print(f"CLOSING ALL DATABASES")
		self.candConn.close()