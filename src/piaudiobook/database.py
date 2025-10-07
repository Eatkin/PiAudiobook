"""Module for database handling."""

import logging
import sqlite3
import threading
from typing import Any, Optional

from piaudiobook.common import AudiobookEntry
from piaudiobook.common import LIBRARY_DB
from piaudiobook.common import WORKDIR
from piaudiobook.logging_config import setup_logging


class DatabaseHandler:
    """Singleton SQLite handler for library and metadata management."""
    _instance = None
    _lock = threading.Lock()

    def __init__(self, db_path: str = str(LIBRARY_DB)) -> None:
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()
        self.books: Optional[list[AudiobookEntry]] = None

    @classmethod
    def get_instance(cls) -> "DatabaseHandler":
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = cls()
        return cls._instance

    def _init_schema(self) -> None:
        """Initialise tables if they don't exist."""
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS library (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    author TEXT,
                    filepath TEXT NOT NULL
                )
            """)
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS metadata (
                    id INTEGER PRIMARY KEY,
                    last_played TIMESTAMP,
                    position INTEGER DEFAULT 0,
                    is_last_played INTEGER DEFAULT 0,
                    FOREIGN KEY (id) REFERENCES library(id) ON DELETE CASCADE
                )
            """)

    def add_book(self, title: str, author: str, filepath: str) -> int:
        """Insert a new book into library and metadata."""
        with self.conn:
            # Check if book already exists
            cur = self.conn.execute(
                "SELECT id FROM library WHERE filepath = ?",
                (filepath,)
            )
            row = cur.fetchone()
            if row:
                logging.debug(f"Book already exists: {title} at {filepath}")
                return row[0]
            cur = self.conn.execute(
                "INSERT INTO library (title, author, filepath) VALUES (?, ?, ?)",
                (title, author, filepath)
            )
            book_id = cur.lastrowid
            self.conn.execute("INSERT INTO metadata (id) VALUES (?)", (book_id,))
            logging.debug(f"Added book {title} (id={book_id})")
            return book_id

    def update_metadata(
        self,
        book_id: int,
        position: Optional[int] = None,
        last_played: Optional[str] = None,
        is_last_played: Optional[bool] = None
    ) -> None:
        """Update metadata fields selectively."""
        updates, values = [], []
        if position is not None:
            updates.append("position = ?")
            values.append(position)
        if last_played is not None:
            updates.append("last_played = ?")
            values.append(last_played)
        if is_last_played is not None:
            updates.append("is_last_played = ?")
            values.append(int(is_last_played))
        if not updates:
            return
        values.append(book_id)
        logging.debug(f"Updating metadata for book id {book_id}: {updates}, {values}")
        with self.conn:
            self.conn.execute(
                f"UPDATE metadata SET {', '.join(updates)} WHERE id = ?",
                tuple(values)
            )

    def get_book_by_id(self, book_id: int) -> Optional[dict[str, Any]]:
        cur = self.conn.execute("""
            SELECT l.id, l.title, l.author, l.filepath,
                   m.last_played, m.position, m.is_last_played
            FROM library l
            JOIN metadata m ON l.id = m.id
            WHERE l.id = ?
        """, (book_id,))
        row = cur.fetchone()
        if not row:
            return None
        keys = ["id", "title", "author", "filepath", "last_played", "position", "is_last_played"]
        return dict(zip(keys, row))

    def get_last_played(self) -> Optional[dict[str, Any]]:
        cur = self.conn.execute("""
            SELECT l.id, l.title, l.author, l.filepath
            FROM library l
            JOIN metadata m ON l.id = m.id
            WHERE m.is_last_played = 1
            LIMIT 1
        """)
        row = cur.fetchone()
        if not row:
            return None
        return AudiobookEntry(*row)

    def mark_as_last_played(self, book_id: int) -> None:
        with self.conn:
            self.conn.execute("UPDATE metadata SET is_last_played = 0")
            self.conn.execute("UPDATE metadata SET is_last_played = 1 WHERE id = ?", (book_id,))

    def list_books(self) -> list[dict[str, Any]]:
        if self.books is not None:
            return self.books
        cur = self.conn.execute("SELECT id, title, author, filepath FROM library")
        rows = cur.fetchall()
        self.books = [AudiobookEntry(*row) for row in rows]
        return self.books
