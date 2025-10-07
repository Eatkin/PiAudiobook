"""Audio handling utilities."""

import pathlib

from mpv import MPV

class AudioPlayer:
    """Class to handle audio playback using mpv."""
    def __init__(self) -> None:
        """Initialises the audio player."""
        self.player = MPV()
        self.current_path = None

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
        self.player.pause = True

    def resume(self) -> None:
        """Resume playback."""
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

    def _reset_player(self) -> None:
        """Reset the player state."""
        self.player.stop()
        self.current_path = None
        self.player.terminate()
        self.player = MPV()
