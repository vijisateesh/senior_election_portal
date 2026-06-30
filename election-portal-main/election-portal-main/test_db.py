import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_url = os.environ.get("DATABASE_URL")
print(f"Attempting to connect to database URL: {db_url.split('@')[-1] if db_url else 'None'}")

try:
    if "sslmode=" not in db_url and "localhost" not in db_url:
        if "?" in db_url:
            db_url += "&sslmode=require"
        else:
            db_url += "?sslmode=require"
            
    conn = psycopg2.connect(db_url)
    print("SUCCESS: Connected to the database successfully!")
    cur = conn.cursor()
    cur.execute("SELECT version();")
    print("Database version:", cur.fetchone()[0])
    
    # Check tables
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public';")
    print("Tables found:", [row[0] for row in cur.fetchall()])
    
    cur.close()
    conn.close()
except Exception as e:
    print("\nCONNECTION FAILED!")
    print("Error Details:", str(e))
