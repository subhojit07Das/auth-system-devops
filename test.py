from sqlalchemy import text
from app.db.session import engine

with engine.connect() as conn:
    print(conn.execute(text("SELECT 1")).scalar())
