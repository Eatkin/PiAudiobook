"""Module for building the audiobook library."""
import logging

from mutagen.mp4 import MP4

from piaudiobook.common import WORKDIR
from piaudiobook.database import DatabaseHandler
from piaudiobook.library import Library
from piaudiobook.logging_config import setup_logging

def build_library() -> list[dict[str, str]]:
    """Scans the WORKDIR for MP4 files and builds a library of audiobooks."""
    db = DatabaseHandler.get_instance()

    for mp4_path in WORKDIR.rglob("*.m4b"):
        audio = MP4(mp4_path)
        title = audio.tags.get("\xa9nam", [mp4_path.stem])[0]
        author = audio.tags.get("\xa9ART", ["Unknown"])[0]

        # Resolve path to relpath from WORKDIR - library location may change
        try:
            path = mp4_path.resolve().relative_to(WORKDIR.resolve())
        except ValueError:
            path = mp4_path.name
        db.add_book(title, author, str(path))
        logging.debug(f"Found audiobook: {title} by {author} at {mp4_path}")

def validate_library() -> None:
    """Validate that all audiobook files in the database exist."""
    library = Library()
    library.validate()

def main() -> None:
    """Main function to build the library and write it to a CSV file."""
    setup_logging()
    logging.info("Building audiobook library...")
    build_library()
    logging.info("Library build complete.")

if __name__ == "__main__":
    main()
