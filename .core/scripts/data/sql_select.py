from misc.timemaster import past_date_time


class SqlSelect:
    def __init__(self, database):
        self.database = database

        self.table_name = None
        self.target_fields = []
        self.conditions = []


    def _add_condition(self, clause, params, fields):
        self.conditions.append((clause, tuple(params), tuple(fields)))
        return self


    def from_table(self, table_name):
        self.table_name = table_name
        return self


    def fields(self, *target_fields):
        self.target_fields = list(target_fields)
        return self


    def where_field_is(self, field_name, value):
        return self._add_condition(f"{field_name} IS ?", [value], [field_name])


    def curr_user_id_at(self, field_name):
        return self.where_field_is(field_name, self.database.user_id)


    def where_field_one_of(self, field_name, possible_values):
        placeholders = ", ".join(["?"] * len(possible_values))
        return self._add_condition(f"{field_name} IN ({placeholders})", possible_values, [field_name])


    def from_last_n_days(self, field_name, days_period):
        return self._add_condition(f"{field_name} >= ?", [past_date_time(days_period)], [field_name])


    def prohibit_combination(self, **combinations):
        if not combinations:
            raise ValueError("At least one combination must be specified")

        clause = " AND ".join(f"{field} IS ?" for field in combinations.keys())
        return self._add_condition(f"NOT ({clause})", combinations.values(), combinations.keys())


    def run(self, silent=False):
        if not self.table_name:
            raise ValueError("Table name must be specified when running a query")

        clauses = []
        params = []
        fields_to_validate = set(self.target_fields) - {"*"}

        for clause, values, fields in self.conditions:
            clauses.append(clause)
            params.extend(values)
            fields_to_validate.update(fields)

        self.database.validate_data(self.table_name, fields_to_validate, allow_empty=True)

        fields = ", ".join(self.target_fields) or "*"
        query = f"SELECT {fields} FROM {self.table_name}"

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        if not silent:
            self.database.logger.plain(f"Running SQL select query:\n{query}")

        return self.database.select(query, params=params, silent=silent)