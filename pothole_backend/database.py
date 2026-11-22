import sqlite3
from pathlib import Path


DATABASE_PATH = Path("pothole.db")


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    # Foreign key SQLite perlu diaktifkan per connection
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS detection_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            captured_at TEXT NOT NULL,
            received_at TEXT NOT NULL,
            image_path TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            class_id INTEGER NOT NULL,
            class_name TEXT NOT NULL,
            confidence REAL NOT NULL,
            x1 REAL NOT NULL,
            y1 REAL NOT NULL,
            x2 REAL NOT NULL,
            y2 REAL NOT NULL,

            FOREIGN KEY (event_id)
                REFERENCES detection_events(id)
                ON DELETE CASCADE
        )
        """
    )

    connection.commit()
    connection.close()
def insert_to_detection_event():
    connection = get_connection()
    cursor = connection.cursor() 

    cursor.execute(
        """
        INSERT INTO detection_events
        (
            device_id,
            latitude,
            longitude,
            captured_at,
            received_at,
            image_path
        )
        VALUES (?, ?, ?, ?, ?, ?)  
        """
    )
    connection.commit()
    connection.close()
