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
				url TEXT NOT NULL,

				normal_title TEXT NOT NULL,
				normal_publisher TEXT NOT NULL,

				desc TEXT,
				
				status TEXT NOT NULL CHECK (status IN ("SUCCESS", "DUPLICATE", "BLACKLIST", "REJECT")),
				status_details TEXT,
				discovery_dt TEXT NOT NULL,
				
				PRIMARY KEY (job_id, website)
			)
		""")

		self.candConn.commit()


	def select_rows_where(self, *target_columns: str, **column_values_pairs: list[str]):
		where_clauses = []
		subst_args = []

		for column, values in column_values_pairs.items():
			args_placeholder = ", ".join("?" * len(values))
			where_clauses.append(f"{column} IN ({args_placeholder})")
			subst_args.extend(values)

		sql_query = f"SELECT {', '.join(target_columns)} FROM jobs"

		if where_clauses:
			sql_query += " WHERE " + " AND ".join(where_clauses)

		cursor = self.candConn.execute(sql_query, subst_args)
		return cursor.fetchall()


	def terminate(self):
		print(f"CLOSING ALL DATABASES")
		self.candConn.close()