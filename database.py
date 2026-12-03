import re
import mysql.connector
from mysql.connector import Error
from config import Config


def _validate_db_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("Invalid MYSQL_DATABASE name. Use only letters, numbers, and underscores.")
    return name


def get_db_connection(include_database: bool = True):
    """Create and return a new MySQL database connection using Config."""
    params = {
        "host": Config.MYSQL_HOST,
        "port": Config.MYSQL_PORT,
        "user": Config.MYSQL_USER,
        "password": Config.MYSQL_PASSWORD,
        "use_pure": True,
    }
    if include_database:
        params["database"] = Config.MYSQL_DATABASE

    try:
        return mysql.connector.connect(**params)
    except Error as err:
        print(f"Database connection error: {err}")
        raise


def init_db():
    """Ensure the database, required tables, and indexes exist."""
    db_name = _validate_db_name(Config.MYSQL_DATABASE)

    # 1. Create the database if it does not exist yet
    root_conn = get_db_connection(include_database=False)
    root_cursor = root_conn.cursor()
    try:
        root_cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        root_conn.commit()
    finally:
        root_cursor.close()
        root_conn.close()

    # 2. Create tables and indexes inside the target database
    conn = get_db_connection(include_database=True)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                full_name VARCHAR(100) NOT NULL,
                email VARCHAR(150) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB;
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                title VARCHAR(120) NOT NULL,
                amount DECIMAL(10, 2) NOT NULL,
                category ENUM(
                    'Food',
                    'Travel',
                    'Shopping',
                    'Education',
                    'Medical',
                    'Entertainment',
                    'Bills',
                    'Other'
                ) NOT NULL,
                expense_date DATE NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_expenses_user
                    FOREIGN KEY (user_id) REFERENCES users(id)
                    ON DELETE CASCADE
            ) ENGINE=InnoDB;
            """
        )

        for idx_name, idx_cols in (
            ("idx_expenses_user_date", "(user_id, expense_date)"),
            ("idx_expenses_user_category", "(user_id, category)"),
        ):
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM information_schema.statistics
                WHERE table_schema = %s AND table_name = 'expenses' AND index_name = %s
                """,
                (db_name, idx_name),
            )
            if cursor.fetchone()[0] == 0:
                cursor.execute(f"CREATE INDEX {idx_name} ON expenses {idx_cols}")

        conn.commit()
    finally:
        cursor.close()
        conn.close()