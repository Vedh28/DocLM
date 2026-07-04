"""Script to reset user passwords in the database."""
import bcrypt
from sqlalchemy import create_engine, text


DATABASE_URL = "postgresql+psycopg://postgres:postgres@db:5432/aiplatform"
engine = create_engine(DATABASE_URL)

admin_hash = bcrypt.hashpw(b"Admin@1234", bcrypt.gensalt()).decode()
emp_hash = bcrypt.hashpw(b"Employee@1234", bcrypt.gensalt()).decode()

with engine.connect() as conn:
    conn.execute(
        text("UPDATE users SET password_hash=:h WHERE email=:e"),
        {"h": admin_hash, "e": "admin@corporate.com"},
    )
    conn.execute(
        text("UPDATE users SET password_hash=:h WHERE email=:e"),
        {"h": emp_hash, "e": "employee@corporate.com"},
    )
    conn.commit()
    print("Passwords reset successfully")
    print("Admin:    admin@corporate.com / Admin@1234")
    print("Employee: employee@corporate.com / Employee@1234")
