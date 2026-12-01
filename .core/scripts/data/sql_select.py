from misc.timemaster import past_date_time


class SqlSelect:
    @staticmethod
    def from_table(table_name, logger=None):
        if logger:
            logger.plain(f"Building an SQL select from table {table_name}")

        instance = SqlSelect()
        instance.logger = logger
        instance.table_name = table_name
        instance.field_names = []
        instance.where_clauses = []
        instance.params = []

        return instance


    def fields(self, *field_names):
        if logger:
            if self.field_names:
                self.logger.interruption("Target fields defined more than once, overriding the old ones")

            self.logger.plain(f"Target fields: {', '.join(field_names)}")

        self.field_names = list(field_names)

        return self


    def where_field_is(self, field_name, value):
        if logger:
            self.logger.plain(f"Field {field_name} must be equal to {value}")

        self.where_clauses.append(f"{field_name} = ?")
        self.params.append(value)

        return self


    def where_field_one_of(self, field_name, possible_values):
        if logger:
            self.logger.plain(f"Field {field_name} must be equal to one of: {', '.join(map(str, possible_values))}")

        params_placeholder = ",".join("?" * len(possible_values))
        self.where_clauses.append(f"{field_name} IN ({params_placeholder})")
        self.params.extend(possible_values)

        return self


    def from_last_n_days(self, field_name, days_period):
        past_date = past_date_time(days_period)

        if logger:
            self.logger.plain(f"Limiting selection to the last {days_period} days (since {past_date})")

        self.where_clauses.append(f"{field_name} >= ?")
        self.params.append(past_date)

        return self


    def prohibit_combination(self, **combinations):
        if logger:
            self.logger.plain(f"Fields {', '.join(combinations.keys())} must not be simultaneously equal to {', '.join(map(str, combinations.values()))}")

        internal_clauses = []

        for field, value in combinations.items():
            internal_clauses.append(f"{field} = ?")
            self.params.append(value)

        full_int_clause = " AND ".join(internal_clauses)
        self.where_clauses.append(f"NOT ({full_int_clause})")

        return self


    def get(self):
        if not self.field_names:
            if logger:
                self.logger.interruption("Target fields not defined, setting them to *")

            self.field_names = ["*"]

        sql_query = f"SELECT {','.join(self.field_names)} FROM {self.table_name}"
        full_params = None

        if self.where_clauses:
            full_where_clause = " AND ".join(self.where_clauses)
            sql_query += " WHERE " + full_where_clause
            full_params = tuple(self.params)

        return sql_query, full_params