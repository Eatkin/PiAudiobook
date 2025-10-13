"""Common configuration and utilities for the PiAudiobook project."""

import pathlib
from dataclasses import dataclass

WORKDIR = pathlib.Path("/media/mint/Audiobooks").resolve()
LIBRARY_DB = WORKDIR / "library.db"

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent.resolve()
MODEL_DIR = PROJECT_ROOT / "models"
DEFAULT_MODEL = MODEL_DIR / "vosk-model-small-en-us-0.15"

JARVIS_MODEL = PROJECT_ROOT / "models" / "hey_jarvis_v0.1.onnx"

COMMAND_MAX_WAIT = 10  # seconds to wait for a command after wake word before timing out

METADATA_SAVE_INTERVAL = 20 # seconds between periodic metadata saves during playback

_command_resolver = {
    "play": ["play", "start", "read"],
    "pause": ["pause"],
    "resume": ["resume", "continue"],
    "stop": ["stop"],
    "quit": ["quit", "exit", "close"],
    "cancel": ["cancel", "never mind", "forget it", "no"],
    "restart": ["restart"],
    "forward": ["forward", "go forward"],
    "backward": ["backward", "go back", "back"],
    # NOTE: Many variations allowing examples such as "set a 15 minute sleep timer", "set timer for 10 minutes"
    "set sleep timer": ["set sleep timer", "set a sleep timer", "set timer", "set a timer", "set", "set a"]
}

# Valid commands links actions to possible voice commands
# So we have basically user input -> action instead of action -> [possible inputs]
# Makes more sense for matching
VALID_COMMANDS = {}
for action, commands in _command_resolver.items():
    for command in commands:
        VALID_COMMANDS[command] = action

MAX_COMPOUND_ACTION_LENGTH = max(len(cmd.split()) for cmd in VALID_COMMANDS.keys())

# For converting spoken numbers to integers
NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "half": 0.5,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
}

@dataclass
class AudiobookEntry:
    """Dataclass representing an audiobook entry."""
    id: int
    title: str
    author: str
    filepath: str
