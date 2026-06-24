import pandas as pd
from sqlalchemy import create_engine

DATABASE_URL = (
    "postgresql+psycopg2://hospital_user:hospital_pass@localhost:5433/hospital_db"
)

engine = create_engine(DATABASE_URL)

csv_files = {
    "hospitals": "data/hospitals.csv",
    "doctors": "data/doctors.csv",
    "departments": "data/departments.csv",
    "patient_visits": "data/patient_visits.csv",
    "hospital_metrics": "data/hospital_metrics.csv",
    "users": "data/users.csv"
}

for table_name, file_path in csv_files.items():

    print(f"\nLoading {table_name}...")

    df = pd.read_csv(file_path)

    df.to_sql(
        table_name,
        engine,
        if_exists="replace",
        index=False
    )

    print(f"✅ Loaded {len(df)} rows")

print("\n🎉 All tables loaded successfully!")