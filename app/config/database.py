from sqlalchemy import create_engine

DATABASE_URL = (
    "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"
)

engine = create_engine(DATABASE_URL)