from app.db.base import Base
from app.db.session import engine
# Importing the models registers the tables on Base. Do not remove.
import app.models  # noqa: F401

Base.metadata.create_all(bind=engine)
print("Tables Created")
