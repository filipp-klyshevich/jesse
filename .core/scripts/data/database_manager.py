import sqlite3

from tabulate import tabulate

from data.sql_select import SqlSelect



class DatabaseManager:

	TABLES = {"users", "sessions", "jobs", "ai_requests"}


	def __init__(self, logger):
		self.logger = logger
		self.dbConn = sqlite3.connect(f".core/job_records.db")

		self.logger.plain(f"Database connection established")

		self._create_tables()
		self._column_names = {}

		self.session_id = None
		self.user_id = None
		self.user_name = None



	def _create_tables(self):
		self.dbConn.execute("PRAGMA foreign_keys = ON")

		# Users table
		self.dbConn.execute("""
			CREATE TABLE IF NOT EXISTS users (
				id INTEGER PRIMARY KEY,
				name TEXT NOT NULL UNIQUE,
				created_at TEXT NOT NULL
			)
		""")


		# Sessions table
		self.dbConn.execute("""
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
		self.dbConn.execute("""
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
				work_modes INTEGER CHECK (work_modes BETWEEN 1 AND 7),

				discovery_timestamp TEXT NOT NULL,
				verdict TEXT NOT NULL CHECK (verdict IN ('SUCCESS', 'REJECT', 'INVALID_LANG', 'INVALID_LOC', 'DUPLICATE', 'BLACKLIST')),
				verdict_data TEXT,
				verdict_stage TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (verdict_stage IN ('PREVIEW', 'EN_MASSE', 'EVALUATION', 'UNKNOWN')),

				FOREIGN KEY (session_id) REFERENCES sessions(id),
				FOREIGN KEY (user_id) REFERENCES users(id),

				UNIQUE (external_id, website, user_id)
			)
		""")


		# AI requests table
		self.dbConn.execute("""
			CREATE TABLE IF NOT EXISTS ai_requests (
				id INTEGER PRIMARY KEY,
				session_id INTEGER,

				type TEXT NOT NULL CHECK (type IN ("BROADEN_QUERY", "ID_DUPES", "EN_MASSE", "EXTRACT_META", "OPT_DESC", "EVAL_OFFER", "GEN_CV", "SHORTEN_TEXT", "GEN_COVER")),
				sent_timestamp TEXT NOT NULL,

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
				error_type TEXT,

				FOREIGN KEY (session_id) REFERENCES sessions(id),
				FOREIGN KEY (job_id) REFERENCES jobs(id)
			)
		""")


		# Some database indexes for optimization
		self.dbConn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_dup_search ON jobs (user_id, normalized_title, normalized_publisher)")
		self.dbConn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_discovery ON jobs (user_id, discovery_timestamp);")


		self.dbConn.commit()
		self.logger.plain("Table setup complete")



	def validate_data(self, table, columns, modifying_op=False, allow_empty=False):
		# Validating table name
		if table not in self.TABLES:
			raise ValueError(f"Unknown table name: {table}")

		# Preventing empty data
		if not columns and not allow_empty:
			raise ValueError(f"No fields provided for operation on table {table}")

		# Lazily loading column names
		if table not in self._column_names:
			rows = self.dbConn.execute(f'PRAGMA table_info("{table}")').fetchall()

			if not rows:
				raise ValueError(f"Table {table} is not loaded correctly")

			self._column_names[table] = {row[1] for row in rows}

		# Validating column names
		unknown_data = columns - self._column_names[table]

		if unknown_data:
			raise ValueError(f"Unknown fields in {table}: {unknown_data}")

		# Protecting immutable fields
		if modifying_op and "id" in columns:
			raise ValueError("Cannot modify primary key")



	def terminate(self):
		self.logger.plain(f"Closing all databases...")
		self.dbConn.close()



# ===== Primary db methods ============================================================================



	def insert(self, table, **data):
		self.validate_data(table, data.keys())

		columns = ", ".join(f'"{field}"' for field in data)
		placeholders = ", ".join("?" for _ in data)
		query = (f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})')

		with self.dbConn:
			cursor = self.dbConn.execute(query, tuple(data.values()))

		self.logger.plain(f"Inserted {cursor.rowcount} row{'s' if cursor.rowcount > 1 else ''} into {table}")
		return cursor.lastrowid



	def update(self, table, record_id, **data):
		self.validate_data(table, data.keys(), modifying_op=True)

		assignments = ", ".join(f'"{field}" = ?' for field in data)
		query = (f'UPDATE "{table}" SET {assignments} WHERE id = ?')

		with self.dbConn:
			cursor = self.dbConn.execute(query, (*data.values(), record_id))

		if cursor.rowcount:
			self.logger.plain(f"Updated {len(data)} value{'s' if len(data) > 1 else ''} for record with ID = {record_id} in table {table}")
		else:
			self.logger.interruption(f"Failed to update values for record with ID = {record_id} in table {table}")

		return cursor.rowcount



	def select(self, select_query, params=None, silent=False):
		cursor = self.dbConn.execute(select_query, params if params else ())
		selected_rows = cursor.fetchall()

		if not silent:
			if selected_rows:
				self.logger.plain(f"Selected {len(selected_rows)} row{'s' if len(selected_rows) > 1 else ''}, preview:")
				self.logger.plain(tabulate(selected_rows[:3], tablefmt="plain"))
			else:
				self.logger.plain(f"No rows selected")

		return selected_rows



	def exists(self, table, **conditions):
		self.validate_data(table, conditions.keys())
		where_clause = " AND ".join(f'"{field}" IS ?' for field in conditions)
		query = (f'SELECT 1 FROM "{table}" WHERE {where_clause} LIMIT 1')

		cursor = self.dbConn.execute(query, tuple(conditions.values()))

		return cursor.fetchone() is not None



# ===== Helpful wrappers ===============================================================================



	def build_select(self):
		return SqlSelect(self)



	def record_session_init(self, user_name, timestamp):
		user_row = (self.build_select()
			.from_table("users")
			.fields("id")
			.where_field_is("name", user_name)
			.run(silent=True))

		if not user_row:
			raise ValueError(f"User named {user_name} does not exist in the database")

		self.user_name = user_name
		self.user_id = user_row[0][0]

		self.session_id = self.insert("sessions", user_id=user_row[0][0], start_timestamp=timestamp)

		if self.session_id is None:
			raise RuntimeError(f"Failed to record session init for user {user_name}")
		else:
			self.logger.plain(f"Session init recorded for user {user_name} ({self.user_id}) with session ID = {self.session_id}")



	def record_session_end(self, timestamp, status):
		if self.session_id is None:
			self.logger.interruption("Tried to record the end of a session that wasn't initialized")
			return

		updated_rows = self.update("sessions", self.session_id, end_timestamp=timestamp, status=status)

		if updated_rows != 1:
			self.logger.interruption(f"Failed to record session end for session ID = {self.session_id}")
		else:
			self.logger.plain(f"Session end recorded for session ID = {self.session_id} with status {status}")

		self.session_id = None



	def record_job(self, job, timestamp, verdict, *, verdict_data=None, stage):
		if self.session_id is None:
			raise RuntimeError(f"Cannot record jobs before a session is initialized")
			return

		self.logger.plain(f"Inserting job {job.title} by {job.publisher} with status {verdict}, timestamp: {timestamp}")

		return self.insert(
			"jobs",
			external_id=job.job_id, website=job.website, url=job.url,
			session_id=self.session_id, user_id=self.user_id,
			title=job.title, publisher=job.publisher, desc=job.desc,
			normalized_title=job.normalized_title(), normalized_publisher=job.normalized_publisher(),
			location=job.location, work_modes=(job.modes if job.modes != 0 else None),
			discovery_timestamp=timestamp, verdict=verdict, verdict_data=verdict_data, verdict_stage=stage
		)



	def record_ai_request(
		self, *, request_type, timestamp, provider, model, thinking,
		input_tokens, output_tokens, thinking_tokens, cache_write_tokens, cache_read_tokens,
		duration, status, error_type=None
	):
		self.logger.plain(f"Recording AI request of type {request_type} with status {status}")

		return self.insert(
			"ai_requests",
			session_id=self.session_id, type=request_type, sent_timestamp=timestamp,
			provider=provider, model=model, thinking=thinking,
			input_tokens=input_tokens, output_tokens=output_tokens, thinking_tokens=thinking_tokens,
			cache_write_tokens=cache_write_tokens, cache_read_tokens=cache_read_tokens,
			duration=duration, status=status, error_type=error_type
		)


	def invalidate_ai_request(self, *, request_id):
		if not self.exists("ai_requests", id=request_id):
			self.logger.interruption(f"Failed to mark AI request with ID = {request_id} as invalid because it was not recorded")
			return

		self.logger.plain(f"Marking AI request with ID = {request_id} as invalid output")

		return self.update("ai_requests", request_id, status='INVALID_RESPONSE')