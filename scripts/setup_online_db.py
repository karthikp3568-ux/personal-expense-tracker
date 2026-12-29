"""Create the app's tables in an online MySQL-compatible database.

Usage: python scripts/setup_online_db.py HOST [PORT]
Asks for the username and password; neither is saved. Safe to run again.
"""

import getpass
import os
import re
import ssl
import sys

import pymysql

SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "schema.sql")
DB_NAME = "personal_expense_tracker"


def read_statements():
    with open(SCHEMA, encoding="utf-8") as handle:
        sql = re.sub(r"^\s*--.*$", "", handle.read(), flags=re.M)
    return [part.strip() for part in sql.split(";") if part.strip()]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    host = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 4000
    user = input("Username: ").strip()
    password = getpass.getpass("Password (stays hidden while you type or paste): ").strip()

    print("Connecting...")
    try:
        conn = pymysql.connect(
            host=host, port=port, user=user, password=password, charset="utf8mb4",
            ssl=ssl.create_default_context(), connect_timeout=15,
        )
        with conn, conn.cursor() as cursor:
            for statement in read_statements():
                cursor.execute(statement)
            cursor.execute(
                "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", (DB_NAME,)
            )
            count = cursor.fetchone()[0]
    except (pymysql.MySQLError, OSError) as exc:
        sys.exit(f"Did not work: {exc}")
    print(f"Done. {DB_NAME} has {count} tables.")


if __name__ == "__main__":
    main()
