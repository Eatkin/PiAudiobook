"""Audio handling utilities."""

import logging
import pathlib
import threading
import time

from mpv import MPV

import piaudiobook.logging_config

class AudioPlayer:
    """Class to handle audio playback using mpv."""
    def __init__(self) -> None:
        """Initialises the audio player."""
        self.player = MPV()
        self.current_path = None
        self._sleep_timer_thread = None
        self._sleep_timer_stop_event = threading.Event()

    def play(self, path: pathlib.Path) -> None:
        """Play an audio file.
        Args:
            path: Path to the audio file.
        """
        if self.current_path == str(path):
            self.player.resume()
            return

        # Reset if playing a different file
        if self.current_path:
            self._reset_player()

        self.current_path = str(path)
        self.player.play(self.current_path)
        # Shouldn't be paused when starting playback but just in case
        self.player.pause = False

    def pause(self) -> None:
        """Pause playback."""
        if self.current_path:
            self.player.pause = True

    def resume(self) -> None:
        """Resume playback."""
        if self.current_path:
            self.player.pause = False

    def stop(self) -> None:
        """Stop playback."""
        self.player.stop()
        self._reset_player()

    def seek(self, seconds: float) -> None:
        """Seek forward/backward by seconds.
        Args:
            seconds: Number of seconds to seek. Positive to seek forward, negative to seek backward.
        """
        self.player.seek(seconds, reference='relative')

    def set_position(self, seconds: float) -> None:
        """Jump to an absolute position in seconds.
        Args:
            seconds: Position in seconds to jump to.
        """
        self.player.time_pos = seconds

    def get_position(self) -> float:
        """Get current playback position in seconds."""
        return self.player.time_pos

    def set_sleep_timer(self, seconds: float) -> None:
        """Stop playback after seconds (non-blocking).
        Args:
            seconds: Number of seconds to wait before stopping playback.
        """
        self._cancel_sleep_timer()
        self._sleep_timer_stop_event.clear()
        self._sleep_timer_thread = threading.Thread(
            target=self._sleep_timer_worker,
            args=(seconds,),
            daemon=True,
        )
        self._sleep_timer_thread.start()
        logging.info(f"Sleep timer set for {seconds} seconds.")

    def _reset_player(self) -> None:
        """Reset the player state."""
        self.player.stop()
        self.current_path = None
        self.player.terminate()
        self._stop_sleep_timer()
        self.player = MPV()

    def _stop_sleep_timer(self) -> None:
        """Stop the sleep timer if running."""
        if self._sleep_timer_thread and self._sleep_timer_thread.is_alive():
            self._sleep_timer_stop_event.set()
            # Prevent thread trying to join itself
            if threading.current_thread() != self._sleep_timer_thread:
                self._sleep_timer_thread.join()
            self._sleep_timer_stop_event.clear()
            self._sleep_timer_thread = None

    def _sleep_timer_worker(self, seconds: float) -> None:
        """Worker thread to handle sleep timer countdown.
        Args:
            seconds: Number of seconds to wait before stopping playback.
        """
        end_time = time.time() + seconds
        while time.time() < end_time:
            if self._sleep_timer_stop_event.is_set():
                return
            time.sleep(1)
        self.stop()

    def _cancel_sleep_timer(self) -> None:
        """Cancel any existing sleep timer."""
        if self._sleep_timer_thread and self._sleep_timer_thread.is_alive():
            self._sleep_timer_stop_event.set()
            self._sleep_timer_thread.join(timeout=0.1)
        self._sleep_timer_thread = None
