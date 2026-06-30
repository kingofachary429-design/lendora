from models import create_tables

# Use the same database path as the Flask app to avoid missing-table issues.
create_tables()
print("Database schema initialized successfully")