import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        database="ai_meeting_db",
        user="postgres",
        password=os.environ["DB_PASSWORD"],
        port=5433
    )