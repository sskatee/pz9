import mysql.connector
from mysql.connector import Error
from typing import Type, List, Dict, Optional, Any, Tuple

class Database:
    def __init__(self, host: str, user: str, password: str, database: str, db_type: str = 'mysql'):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.connection = None
        self.cursor = None
        self.db_type = db_type

    def connect(self):
        if self.connection is None or not self.connection.is_connected():
            if self.db_type == 'mysql':
                self.connection = mysql.connector.connect(
                    host=self.host,
                    user=self.user,
                    password=self.password,
                    database=self.database
                )
                self.cursor = self.connection.cursor(dictionary=True)
            elif self.db_type == 'postgres':
                import psycopg2
                self.connection = psycopg2.connect(
                    host=self.host,
                    user=self.user,
                    password=self.password,
                    dbname=self.database
                )
                self.cursor = self.connection.cursor(cursor_factory=psycopg2.extras.DictCursor)

    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.connection and self.connection.is_connected() or hasattr(self.connection, 'close'):
            self.connection.close()
        self.cursor = None
        self.connection = None

    def _build_filters(self, filters: Optional[Dict[str, Tuple[str, Any]]]) -> Tuple[str, List[Any]]:

        if not filters:
            return '', []

        parts = []
        params = []

        for key, value in filters.items():
            if isinstance(value, tuple):
                operator, val = value
            else:
                operator, val = '=', value
            parts.append(f"{key} {operator} %s")
            params.append(val)

        return ' WHERE ' + ' AND '.join(parts), params

    def create_table_users(self):
        self.connect()
        create_table_query = """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100),
            age INT
        )
        """ if self.db_type == 'postgres' else """
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100),
            age INT
        )
        """
        self.cursor.execute(create_table_query)
        self.connection.commit()

    def create_table_address(self):
        self.connect()
        create_table_query = """
        CREATE TABLE IF NOT EXISTS email_address (
            id SERIAL PRIMARY KEY,
            user_id INT REFERENCES users(id),
            address VARCHAR(100)
        )
        """ if self.db_type == 'postgres' else """
        CREATE TABLE IF NOT EXISTS email_address (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT,
            address VARCHAR(100),
            CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
        self.cursor.execute(create_table_query)
        self.connection.commit()

    def create(self, table: str, data: Dict[str, Any]) -> int:
        self.connect()
        columns = ', '.join(data.keys())
        placeholders = ', '.join(['%s'] * len(data))
        sql = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
        self.cursor.execute(sql, list(data.values()))
        self.connection.commit()
        if self.db_type == 'postgres':
            self.cursor.execute("SELECT LASTVAL()")
            return self.cursor.fetchone()[0]
        else:
            return self.cursor.lastrowid

    def read(self, table: str,
             filters: Optional[Dict[str, Tuple[str, Any]]] = None,
             order_by: Optional[str] = None,
             limit: Optional[int] = None) -> List[Dict]:
        self.connect()
        sql = f"SELECT * FROM {table}"
        filter_str, params = self._build_filters(filters)
        sql += filter_str
        if order_by:
            sql += f" ORDER BY {order_by}"
        if limit:
            sql += f" LIMIT {limit}"
        self.cursor.execute(sql, params)
        return self.cursor.fetchall()

    def update(self, table: str, obj_id: int, new_values: Dict[str, Any]) -> int:
        self.connect()
        set_clause = ', '.join([f"{k} = %s" for k in new_values])
        sql = f"UPDATE {table} SET {set_clause} WHERE id = %s"
        params = list(new_values.values()) + [obj_id]
        self.cursor.execute(sql, params)
        self.connection.commit()
        return self.cursor.rowcount

    def delete(self, table: str, obj_id: int) -> int:
        self.connect()
        sql = f"DELETE FROM {table} WHERE id = %s"
        self.cursor.execute(sql, (obj_id,))
        self.connection.commit()
        return self.cursor.rowcount

    def join(self, select_fields: str, table1: str, table2: str,
             join_type: str, on_condition: str,
             filters: Optional[Dict[str, Tuple[str, Any]]] = None,
             order_by: Optional[str] = None,
             limit: Optional[int] = None) -> List[Dict]:

        self.connect()
        sql = f"SELECT {select_fields} FROM {table1} {join_type} JOIN {table2} ON {on_condition}"
        filter_str, params = self._build_filters(filters)
        sql += filter_str
        if order_by:
            sql += f" ORDER BY {order_by}"
        if limit:
            sql += f" LIMIT {limit}"
        self.cursor.execute(sql, params)
        return self.cursor.fetchall()

    def union(self, queries: List[str], filters: Optional[Dict[str, Tuple[str, Any]]] = None) -> List[Dict]:
        self.connect()
        full_query = ' UNION '.join(queries)
        params = []

        if filters:
            filter_str, filter_params = self._build_filters(filters)
            full_query = f"SELECT * FROM ({full_query}) AS sub {filter_str}"
            params.extend(filter_params)

        self.cursor.execute(full_query, params)
        return self.cursor.fetchall()

if __name__ == "__main__":
    db = Database(host='srv221-h-st.jino.ru', user='j30084097_137', password='Gruppa137', database='j30084097_137', db_type='mysql')
    '''
    res_join = db.join(
        select_fields="users.name, email_address.address",
        table1="users",
        table2="email_address",
        join_type="INNER",
        on_condition="users.id = email_address.user_id",
        filters=None,
        order_by="users.name",
        limit=10
    )
    print("JOIN:")
    for i in res_join:
        print(i)
    '''
    q1 = "SELECT id, name, age FROM users WHERE age > 30"
    q2 = "SELECT id, name, age FROM users WHERE age < 18"

    res_union = db.union(
        queries=[q1, q2],
        filters={
            'name': ('LIKE', 'М%')
        }
    )

    print("UNION:")
    for j in res_union:
        print(j)

    '''
    # Прочитать пользователей с age=30
    users_30 = db.read('users', filters={'age': 30})
    print("Пользователи с возрастом 30:", users_30)

    # Обновить пользователя
    count_updated = db.update('users', user_id, {'age': 20})
    print(f"Обновлено записей: {count_updated}")
    
    count_deleted = db.delete('users', user_id)
    print(f"Удалено записей: {count_deleted}")
    '''
    db.close()