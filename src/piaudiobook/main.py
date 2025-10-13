"""Main entrypoint for PiAudiobook application."""
import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from piaudiobook.audio import AudioPlayer
from piaudiobook.common import METADATA_SAVE_INTERVAL
from piaudiobook.common import WORKDIR
from piaudiobook.database import DatabaseHandler
from piaudiobook.library import Library
from piaudiobook.logging_config import setup_logging
from piaudiobook.voice import listen_command
from piaudiobook.voice import parse_command
from piaudiobook.voice import speak
from piaudiobook.wake import await_wake_word
from piaudiobook.utils import fuzzy_search
from piaudiobook.utils import parse_time


class AudiobookApp:
    """Main application class for PiAudiobook.
    Contains the main loop and coordinates components.
    Includes metadata write thread for periodic saving.
    """
    def __init__(self) -> None:
        """Initialises the application components."""
        setup_logging()
        self.library = Library()
        self.player = AudioPlayer()
        self.db = DatabaseHandler.get_instance()
        self.current_book = None
        self.quit = False
        logging.info("Audiobook application initialised.")
        # Metadata thread/stop event/active flag
        self._metadata_thread = None
        self._metadata_stop_event = threading.Event()
        self._metadata_active = False

    def update_book_metadata(self) -> None:
        """Update the metadata for the current book."""
        if self.current_book:
            self.db.update_metadata(
                self.current_book.id,
                last_played=datetime.now(),
                position=self.player.get_position()
            )

    def await_command(self) -> dict[str, str]:
        """Wait for a voice command after wake word."""
        logging.info("Awaiting wake word...")
        await_wake_word()
        self._pause_metadata_daemon()
        self.player.pause()
        logging.info("Listening for command...")
        query = listen_command()
        command = parse_command(query)
        return command

    def execute_command(self, command: dict[str, str]) -> None:
        """Execute a parsed voice command.
        Args:
            command: The parsed command dictionary.
        """
        requires_book_actions = ["resume", "stop", "restart", "forward", "backward", "set sleep timer"]
        if command['action'] in requires_book_actions and not self.current_book:
            speak("No book is currently loaded. Please play a book first.")
            return

        if command['action'] == "stop":
            self.update_book_metadata()
            self.player.stop()
            self.current_book = None
            speak("Playback stopped.")
        elif command['action'] == "pause":
            self.update_book_metadata()
            self.player.pause()
            speak("Playback paused.")
        elif command['action'] == "resume":
            self.player.resume()
            speak("Playback resumed.")
        elif command['action'] == "quit":
            self.send_quit_signal()
        elif command['action'] == "cancel":
            speak("Cancelled.")
            self.player.resume()
        elif command['action'] == "play":
            params = command.get('params', '')
            self.play_book(params)
        elif command['action'] == "restart":
            params = command.get('params', '')
            res = self.restart_book(params)
            if not res:
                self.player.resume()
        elif command['action'] in ["forward", "backward"]:
            self.seek(command)
        elif command['action'] == "set sleep timer":
            params = command.get('params', '')
            if params:
                self.set_sleep_timer(params)
        else:
            logging.debug(f"Unknown action: {command['action']}")
            speak("Unknown command.")
            self.player.resume()

        # Integrate - play/resume/seek starts it, stop/pause/quit stops it
        if command['action'] in ["play", "resume", "forward", "backward"]:
            self._start_metadata_daemon()
        elif command['action'] in ["stop", "pause", "quit"]:
            self._stop_metadata_daemon()

    def play_book(self, params: str) -> None:
        """Play a book based on the search parameters.
        Args:
            params: The search parameters (book title or keywords).
        """
        if not params:
            if self.current_book:
                self.player.resume()
            else:
                speak("Please specify a book to play.")
            return

        book = self.library.search(params)
        if not book:
            logging.info("Book not found")
            speak("Could not find the specified book.")
            if self.current_book:
                self.player.resume()
            return

        logging.info(f"Playing {book.title} by {book.author}")
        speak(f"Playing {book.title} by {book.author}")
        # Retrieve book metadata from database
        metadata = self.db.get_book_by_id(book.id)
        logging.debug(f"Book metadata: {metadata}")
        # Mark this book as last played
        self.db.mark_as_last_played(book.id)
        # Start playback - set position if not zero
        self.player.play(WORKDIR / Path(book.filepath))
        logging.debug("Waiting for playback to start...")
        # Block until playback starts
        self.player.player.wait_until_playing()
        logging.debug("Playback started.")
        last_position = metadata.get('position', 0) if metadata else 0
        if last_position and last_position > 0:
            # Check how close to the end of the book we are
            duration = self.player.player.duration
            if duration and last_position >= duration - 30:
                logging.info("Last position near end of book, restarting from beginning.")
                last_position = 0  # Restart if within last 30 seconds
                self.player.set_position(0)
            else:
                logging.info(f"Resuming from position {last_position}")
                self.player.set_position(metadata.get('position', 0))
            self.update_book_metadata()
        self.current_book = book

    def restart_book(self, params: str) -> bool:
        """Restart the current book or a specified book.
        Args:
            params: The search parameters (book title or keywords).
        Returns:
            True if a book was restarted, False otherwise.
        """
        if not params and not self.current_book:
            return False

        # Do a fuzzy search to make sure we're confident user has said 'restart book' or similar
        matches = fuzzy_search(params, ["book", "audiobook", "my book"], limit=3)
        if not matches or matches[0][1] < 80:
            return False

        book = self.current_book
        if book:
            logging.info(f"Restarting {book.title} by {book.author}")
            speak(f"Restarting {book.title} by {book.author}")
            self.player.resume()
            self.player.player.wait_until_playing()
            self.player.set_position(0)
            self.update_book_metadata()

            return True
        return False

    def seek(self, command: dict[str, str]) -> None:
        """Seek forward or backward in the current book.
        Args:
            command: The parsed command dictionary with action and params.
        """
        params = command.get('params', '')
        if params:
            seconds, extracted_time = parse_time(params)
            if seconds is not None:
                if command['action'] == "backward":
                    seconds = -seconds
                speak(f"Seeking {'forward' if seconds > 0 else 'backward'} {extracted_time}.")
                self.player.resume()
                self.player.player.wait_until_playing()
                self.player.seek(seconds)
            else:
                logging.debug(f"Could not parse time from params: {params}")
                speak("Could not understand the seek duration.")
                self.player.resume()

    def set_sleep_timer(self, params: str) -> None:
        """Set a sleep timer to stop playback after a certain duration.
        Args:
            params: The time duration as a string (e.g., "15 minutes").
        """
        if params:
            seconds, extracted_time = parse_time(params)
            if seconds is not None and seconds > 0:
                speak(f"Setting a sleep timer for {extracted_time}.")
                logging.info(f"Setting sleep timer for {seconds} seconds.")
                self.player.set_sleep_timer(seconds)
                self.player.resume()
            else:
                logging.debug(f"Could not parse time from params: {params}")
                speak("Could not understand the timer duration.")
        else:
            speak("Please specify a duration for the sleep timer.")

    def send_quit_signal(self) -> None:
        """Send a quit signal to the application."""
        self.update_book_metadata()
        self.player.stop()
        speak("Goodbye.")
        logging.info("Application exiting.")
        self.quit = True
        self._stop_metadata_daemon()

    def run(self) -> None:
        """Main application loop."""
        while True:
            command = self.await_command()
            if not command:
                logging.info("No command recognised.")
                self.player.resume()
            else:
                logging.info(f"Command recognised: {command}")
                self.execute_command(command)

            if self.quit:
                break

    def _start_metadata_daemon(self):
        """Start or resume periodic metadata saving."""
        if self._metadata_thread and self._metadata_thread.is_alive():
            logging.debug("Resuming metadata daemon.")
            self._metadata_active = True
            return
        # Start new thread if not running
        logging.debug("Starting metadata daemon.")
        self._metadata_stop_event.clear()
        self._metadata_active = True
        self._metadata_thread = threading.Thread(
            target=self._metadata_worker,
            daemon=True,
            name="MetadataSaver",
        )
        self._metadata_thread.start()

    def _metadata_worker(self):
        """Thread that periodically writes playback metadata."""
        while not self._metadata_stop_event.is_set():
            if not self.current_book:
                return
            if self._metadata_active and self.player.player and not self.player.player.pause:
                self.update_book_metadata()
            time.sleep(METADATA_SAVE_INTERVAL)

    def _pause_metadata_daemon(self):
        """Temporarily pause metadata saving (e.g., while listening for commands)."""
        self._metadata_active = False
        logging.debug("Pausing metadata daemon.")

    def _stop_metadata_daemon(self):
        """Completely stop metadata thread."""
        logging.debug("Stopping metadata daemon.")
        self._metadata_active = False
        self._metadata_stop_event.set()
        if self._metadata_thread and self._metadata_thread.is_alive():
            self._metadata_thread.join()
        self._metadata_thread = None


def main() -> None:
    """Core application loop."""
    app = AudiobookApp()
    app.run()

    exit(0)


if __name__ == "__main__":
    main()
