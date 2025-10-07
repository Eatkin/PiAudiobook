"""Library module for loading and searching audiobooks."""

import logging
from typing import Optional

from piaudiobook.common import WORKDIR
from piaudiobook.database import DatabaseHandler
from piaudiobook.logging_config import setup_logging
from piaudiobook.utils import normalise_string
from piaudiobook.utils import fuzzy_search


class Library:
    """Class representing the audiobook library."""
    def __init__(self) -> None:
        """Initialises the audiobook library from library csv."""
        setup_logging()
        self.db = DatabaseHandler.get_instance()
        self.entries = self.db.list_books()

        logging.info(f"Loaded {len(self.entries)} audiobooks from library.")

    def validate(self) -> None:
        """Validate that all audiobook files exist."""
        missing_files = []
        for entry in self.entries:
            path = WORKDIR / entry.filepath
            if not path.exists():
                missing_files.append(entry)
                logging.warning(f"Missing file: {path}")
        if missing_files:
            logging.error(f"{len(missing_files)} audiobook files are missing.")
        else:
            logging.info("All audiobook files are present.")

    def search(self, query: str, limit: int = 5) -> Optional[dict[str, str]]:
        """Fuzzy search for audiobooks by title.
        Args:
            query: The search string.
            limit: Maximum number of results to return.
        Returns:
            The best matching audiobook entry or None if no good match found.
        """
        # Lowercase the query and titles for case-insensitive matching
        # TODO: Make this search a lot less crappy - possible inclusion of author causing wonky matches
        # choices = {
        #     f"{normalise_string(e.title)} {normalise_string(e.author)}": e for e in self.entries
        # }
        choices = {
            normalise_string(e.title): e for e in self.entries
        }
        query = normalise_string(query)

        # Add the choice "my book" which maps to the last played book
        last_played = self.db.get_last_played()
        if last_played:
            choices["my book"] = self.db.get_last_played()

        logging.debug(f"Searching for '{query}' in {len(choices)} choices.")
        matches = fuzzy_search(query, list(choices.keys()), limit=limit)

        if not matches:
            logging.debug("No matches found.")
            return None
        logging.debug(f"Matches found: {matches}")
        best_match, score, _ = matches[0]
        if score < 60:
            logging.debug(f"No good match found (best score {score}).")
            return None

        logging.info(f"Best match: '{best_match}' with score {score}.")
        return choices[best_match]
