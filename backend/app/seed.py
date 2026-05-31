from .database import initialize_database

if __name__ == "__main__":
    initialize_database()
    print("Initialized SQLite schema and ensured the 15-customer, 30-order seed dataset exists.")
