import os
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

_db_pool = None

def init_pool():
    """Initializes the connection pool using the DATABASE_URL environment variable."""
    global _db_pool
    if _db_pool is not None:
        return

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is missing! Please configure it in your .env file.")

    # Automatically enforce sslmode=require for cloud services (like Supabase)
    if "sslmode=" not in database_url and "localhost" not in database_url and "127.0.0.1" not in database_url:
        if "?" in database_url:
            database_url += "&sslmode=require"
        else:
            database_url += "?sslmode=require"

    try:
        # Create a threaded pool: min 2, max 30 connections to support 1500+ voters smoothly
        _db_pool = pool.ThreadedConnectionPool(2, 30, database_url)
        print("PostgreSQL connection pool initialized successfully.")
    except Exception as e:
        print(f"CRITICAL: Failed to initialize database connection pool: {e}")
        raise e

def get_db_connection():
    """Gets a connection from the connection pool."""
    if _db_pool is None:
        init_pool()
    return _db_pool.getconn()

def release_db_connection(conn):
    """Returns a connection back to the connection pool."""
    if _db_pool is not None and conn is not None:
        _db_pool.putconn(conn)

def execute_query(query, params=None):
    """Executes a query (INSERT, UPDATE, DELETE) and commits changes, releasing the connection."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Database query execution error: {e}")
        raise e
    finally:
        release_db_connection(conn)

def execute_read(query, params=None, fetch_one=False):
    """Executes a read query (SELECT) and returns dictionaries representing rows."""
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params or ())
            if fetch_one:
                return cur.fetchone()
            return cur.fetchall()
    except Exception as e:
        print(f"Database read execution error: {e}")
        raise e
    finally:
        release_db_connection(conn)

def init_db(schema_file_path="schema.sql"):
    """Reads the schema.sql file and sets up the database tables if they do not exist."""
    print("Checking and initializing database schema...")
    if not os.path.exists(schema_file_path):
        print(f"WARNING: Schema file '{schema_file_path}' not found. Skipping initialization.")
        return

    with open(schema_file_path, 'r') as f:
        sql = f.read()

    # We run the script inside a single transaction
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            conn.commit()
        print("Database schema successfully verified/initialized.")
    except Exception as e:
        conn.rollback()
        print(f"CRITICAL: Failed to initialize schema: {e}")
        raise e
    finally:
        release_db_connection(conn)
