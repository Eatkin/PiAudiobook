"""Voice parsing with Vosk."""

import json
import logging
import threading
from datetime import datetime

import sounddevice as sd
import pyttsx3
from vosk import Model
from vosk import KaldiRecognizer

from piaudiobook.logging_config import setup_logging
from piaudiobook.common import COMMAND_MAX_WAIT
from piaudiobook.common import DEFAULT_MODEL
from piaudiobook.common import MAX_COMPOUND_ACTION_LENGTH
from piaudiobook.common import VALID_COMMANDS
from piaudiobook.utils import fuzzy_search
from piaudiobook.utils import normalise_string

model = Model(str(DEFAULT_MODEL))
rec = KaldiRecognizer(model, 16000)
engine = pyttsx3.init()

setup_logging()

def listen_command() -> str:
    """Listen for a voice command and return the recognised text.
    Returns:
        The recognised command as a string.
    """
    listen_start = datetime.now()
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16', channels=1) as stream:
        while True:
            data, _ = stream.read(4000)
            buf = bytes(data)
            if rec.AcceptWaveform(buf):
                result = json.loads(rec.Result())
                logging.debug(f"Recognised command: {result.get('text', '')}")
                return result.get("text", "")
            listening_duration = (datetime.now() - listen_start).total_seconds()
            if listening_duration > COMMAND_MAX_WAIT:
                logging.debug("Command listening timed out.")
                return ""

def parse_command(command: str) -> dict[str, str]:
    """Parse a command string into action and parameters."""
    parts = command.strip().split()
    if not parts:
        return {}

    action = ""
    params = ""

    for n in range(min(MAX_COMPOUND_ACTION_LENGTH, len(parts)), 0, -1):
        candidate = normalise_string(" ".join(parts[:n]))
        resolved = resolve_action(candidate, fuzzy=False)
        if resolved:
            action = resolved
            params = " ".join(parts[n:])
            break

    if action:
        logging.debug(f"Parsed command: action={action}, params={params}")
        return {"action": action, "params": params}

    # If nothing matched repeat with fuzzy matching
    for n in range(min(MAX_COMPOUND_ACTION_LENGTH, len(parts)), 0, -1):
        candidate = normalise_string(" ".join(parts[:n]))
        resolved = resolve_action(candidate)
        if resolved:
            action = resolved
            params = " ".join(parts[n:])
            break

    logging.debug(f"Parsed command: action={action}, params={params}")
    return {"action": action, "params": params}


def resolve_action(action: str, fuzzy: bool=True, threshold: int=95) -> str:
    """Resolve the action to a valid command.
    Args:
        action: The action string to resolve.
        fuzzy: Whether to use fuzzy matching if exact match fails.
        threshold: The minimum score for a valid match.
    Returns:
        A valid command string or empty if not recognised.
    """
    all_actions = list(VALID_COMMANDS.keys())
    if action in all_actions:
        command = VALID_COMMANDS[action]
        logging.debug(f"Resolved to command: {command}")
        return command

    if fuzzy:
        # If exact match fails use fuzzy matching with extremely high threshold
        matches = fuzzy_search(action, all_actions, limit=1)
        # If there's any ties prioritise longest match (e.g. restart > start)
        if len(matches) > 1 and matches[0][1] == matches[1][1]:
            matches.sort(key=lambda x: len(x[0]), reverse=True)

        if matches and matches[0][1] >= threshold:
            command = VALID_COMMANDS[matches[0][0]]
            logging.debug(f"Fuzzy resolved to command: {command} (score {matches[0][1]})")
            return command

    logging.debug(f"Unrecognised action: {action}")
    return ""

def speak(text: str) -> None:
    """Speak the given text using TTS.
    Blocking process
    Args:
        text: The text to speak.
    """
    # Use an event to wait until speaking is done
    done = threading.Event()

    def on_finished(name, completed):
        done.set()

    engine.connect('finished-utterance', on_finished)
    engine.say(text)
    engine.runAndWait()
    done.wait()  # safe, minimal CPU usage
