import sqlite3

from tabulate import tabulate



class DatabaseManager:

	TABLES = {"users", "sessions", "jobs", "ai_requests"}


	def __init__(self, candidate_name, logger):
		self.logger = logger
		self.candidate_name = candidate_name
		self.candConn = sqlite3.connect(f"users/{candidate_name}/recorded_jobs.db")

		self.logger.plain(f"Database connection established for {candidate_name}")

		self.create_tables()
		self._column_names = {}



	def create_tables(self):
		self.candConn.execute("PRAGMA foreign_keys = ON")

		# Users table
		self.candConn.execute("""
			CREATE TABLE IF NOT EXISTS users (
				id INTEGER PRIMARY KEY,
				name TEXT NOT NULL,
				created_at TEXT NOT NULL
			)
		""")


		# Sessions table
		self.candConn.execute("""
			CREATE TABLE IF NOT EXISTS sessions (
				id INTEGER PRIMARY KEY,
				user_id INTEGER NOT NULL,

				start_timestamp TEXT NOT NULL,
				end_timestamp TEXT,

				status TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (status IN ('UNKNOWN', 'ERROR', 'INTERRUPTION', 'SUCCESS')),

				FOREIGN KEY (user_id) REFERENCES users(id)
			)
		""")


		# Jobs table
		self.candConn.execute("""
			CREATE TABLE IF NOT EXISTS jobs (
				id INTEGER PRIMARY KEY,
				external_id TEXT NOT NULL,
				website TEXT NOT NULL,
				url TEXT NOT NULL,

				session_id INTEGER NOT NULL,
				user_id INTEGER NOT NULL,

				title TEXT NOT NULL,
				publisher TEXT NOT NULL,
				desc TEXT,

				normalized_title TEXT NOT NULL,
				normalized_publisher TEXT NOT NULL,

				location TEXT,
				work_modes INTEGER NOT NULL DEFAULT 0 CHECK (work_modes BETWEEN 0 AND 7),

				discovered_at TEXT NOT NULL,
				verdict TEXT NOT NULL CHECK (verdict IN ('SUCCESS', 'REJECT', 'INVALID_LANG', 'INVALID_LOC', 'DUPLICATE', 'BLACKLIST')),
				verdict_data TEXT,
				verdict_stage TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (verdict_stage IN ('PREVIEW', 'EN_MASSE', 'EVALUATION', 'UNKNOWN')),

				FOREIGN KEY (session_id) REFERENCES sessions(id),
				FOREIGN KEY (user_id) REFERENCES users(id),

				UNIQUE (external_id, website, user_id)
			)
		""")


		# AI requests table, temporarily unused
		"""self.candConn.execute(
			CREATE TABLE IF NOT EXISTS ai_requests (
				id INTEGER PRIMARY KEY,
				session_id INTEGER NOT NULL,
				job_id INTEGER,

				type TEXT NOT NULL CHECK (verdict_stage IN (add some types)),
				executed_at TEXT NOT NULL,

				provider TEXT NOT NULL,
				model TEXT NOT NULL,
				thinking INTEGER NOT NULL CHECK (thinking IN (0, 1)),

				input_tokens INTEGER,
				output_tokens INTEGER,
				thinking_tokens INTEGER,
				cache_write_tokens INTEGER,
				cache_read_tokens INTEGER,

				duration REAL CHECK (duration >= 0),
				status TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (status IN ('UNKNOWN', 'SUCCESS', 'ERROR', 'TIMEOUT', 'INVALID_RESPONSE')),
				error_data TEXT,

				FOREIGN KEY (session_id) REFERENCES sessions(id),
				FOREIGN KEY (job_id) REFERENCES jobs(id)
			)
		)"""


		# Some database indexes for optimization
		self.candConn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_dup_search ON jobs (user_id, normalized_title, normalized_publisher)")
		self.candConn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_discovery ON jobs (discovered_at)")


    	self.candConn.commit()
    	self.logger.plain("Table setup complete")



	def _validate_data(self, table, data):
		# Validating table name
		if table not in self.TABLES:
			raise ValueError(f"Unknown table name: {table}")

		# Lazily loading column names
		if table not in self._column_names:
			rows = self.candConn.execute(f'PRAGMA table_info("{table}")').fetchall()

			if not rows:
				raise ValueError(f"Table {table} is not loaded correctly")

			self._column_names[table] = {row[1] for row in rows}

		# Validating column names
		unknown_data = data.keys() - self._column_names[table]

		if unknown:
			raise ValueError(f"Unknown fields in {table}: {sorted(unknown)}")

		# Cleaning up data
		clean_data = { key: value for key, value in data.items() if key != "id" }

		return clean_data



	def insert(self, table, **data):
		data = self._validate_data(table, data)

		columns = ", ".join(f'"{field}"' for field in data)
		placeholders = ", ".join("?" for _ in data)
		query = (f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})')

		with self.candConn:
			cursor = self.candConn.execute(query, tuple(data.values()))

		self.logger.plain(f"Inserted {cursor.rowcount} rows into {table}")
		return cursor.lastrowid



	def update(self, table, record_id, **data):
		data = self._validate_data(table, data)

		assignments = ", ".join(f'"{field}" = ?' for field in data)
		query = (f'UPDATE "{table}" SET {assignments} WHERE id = ?')

		with self.candConn:
			cursor = self.candConn.execute(query, (*data.values(), record_id))

		self.logger.plain(f"Updated {len(data)} values for record with ID = {record_id} in table {table}")
		return cursor.rowcount



	def run_select(self, select_query, params=None):
		self.logger.plain("Running the select query...")

		cursor = self.candConn.execute(select_query, params if params else ())
		selected_rows = cursor.fetchall()

		if selected_rows:
			self.logger.plain(f"Selected {len(selected_rows)} rows, preview:")
			self.logger.plain(tabulate(selected_rows[:3], tablefmt="plain"))
		else:
			self.logger.plain(f"No rows selected")

		return selected_rows



	def exists(self, table, **conditions):
		conditions = self._validate_data(table, conditions)
		where_clause = " AND ".join(f'"{field}" IS ?' for field in conditions)
		query = (f'SELECT 1 FROM "{table}" WHERE {where_clause} LIMIT 1')

		cursor = self.candConn.execute(query, tuple(conditions.values()))

		return cursor.fetchone() is not None



	def record_job(self, job, timestamp, verdict, verdict_data=None):
		self.logger.plain(f"Inserting job {job.title} by {job.publisher} with status {verdict}, timestamp: {timestamp}")

		self.candConn.execute("""
			INSERT INTO jobs (job_id, website, title, publisher, url, normalized_title, normalized_publisher, location, work_modes, desc, discovered_at, verdict, verdict_data)
			VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
			""",
			(job.job_id, job.website, job.title, job.publisher, job.url, job.normalized_title(), job.normalized_publisher(), job.location, job.modes, job.desc, timestamp, verdict, verdict_data)
		)

		self.candConn.commit()



	def terminate(self):
		self.logger.plain(f"Closing all databases...")
		self.candConn.close()