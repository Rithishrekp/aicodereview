import sqlite3
import os
import json
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reviews.db")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            language TEXT NOT NULL,
            code TEXT NOT NULL,
            review TEXT NOT NULL,
            static_analysis TEXT,
            repo_name TEXT,
            pr_number INTEGER,
            commit_sha TEXT
        )
    """)
    conn.commit()

    # Dynamic schema update migration
    try:
        cursor.execute("SELECT repo_name FROM reviews LIMIT 1")
    except sqlite3.OperationalError:
        try:
            cursor.execute("ALTER TABLE reviews ADD COLUMN repo_name TEXT")
            cursor.execute("ALTER TABLE reviews ADD COLUMN pr_number INTEGER")
            cursor.execute("ALTER TABLE reviews ADD COLUMN commit_sha TEXT")
            conn.commit()
        except Exception as e:
            print(f"Error during database migration: {e}")
            
    conn.close()

def save_review(language: str, code: str, review: str, static_analysis: dict, repo_name: str = None, pr_number: int = None, commit_sha: str = None) -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    timestamp = datetime.now().isoformat()
    static_analysis_json = json.dumps(static_analysis) if static_analysis else None
    
    cursor.execute(
        "INSERT INTO reviews (timestamp, language, code, review, static_analysis, repo_name, pr_number, commit_sha) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (timestamp, language, code, review, static_analysis_json, repo_name, pr_number, commit_sha)
    )
    conn.commit()
    review_id = cursor.lastrowid
    conn.close()
    return review_id

def get_all_reviews():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, timestamp, language, code, review, static_analysis, repo_name, pr_number, commit_sha FROM reviews ORDER BY id DESC")
    rows = cursor.fetchall()
    
    reviews = []
    for row in rows:
        reviews.append({
            "id": row["id"],
            "timestamp": row["timestamp"],
            "language": row["language"],
            "code": row["code"],
            "review": row["review"],
            "static_analysis": json.loads(row["static_analysis"]) if row["static_analysis"] else None,
            "repo_name": row["repo_name"],
            "pr_number": row["pr_number"],
            "commit_sha": row["commit_sha"]
        })
    conn.close()
    return reviews

def get_review_by_id(review_id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, timestamp, language, code, review, static_analysis, repo_name, pr_number, commit_sha FROM reviews WHERE id = ?", (review_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "id": row["id"],
            "timestamp": row["timestamp"],
            "language": row["language"],
            "code": row["code"],
            "review": row["review"],
            "static_analysis": json.loads(row["static_analysis"]) if row["static_analysis"] else None,
            "repo_name": row["repo_name"],
            "pr_number": row["pr_number"],
            "commit_sha": row["commit_sha"]
        }
    return None

def delete_review_by_id(review_id: int) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    conn.commit()
    changes = conn.total_changes
    conn.close()
    return changes > 0

