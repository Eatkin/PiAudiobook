"""Module for handling wake word detection."""

import logging
import sys

import numpy as np
import openwakeword
import sounddevice as sd

from piaudiobook.common import JARVIS_MODEL
from piaudiobook.logging_config import setup_logging

setup_logging()

# Load the TFLite model
BUFFER_SIZE = 1280  # minimum required by model.predict
model = openwakeword.Model(wakeword_model_paths=[str(JARVIS_MODEL)])

def await_wake_word() -> None:
    """Block until the wake word is detected."""
    logging.info("Waiting for wake word...")
    audio_buffer = np.zeros(0, dtype=np.int16)
    triggered = False

    def audio_callback(indata, frames, time, status):
        nonlocal triggered, audio_buffer
        if status:
            print(status, file=sys.stderr)
        # flatten indata if it is 2D (frames x channels)
        samples = indata.flatten()
        # append to buffer
        audio_buffer = np.concatenate([audio_buffer, samples])
        # process while buffer has enough samples
        while len(audio_buffer) >= BUFFER_SIZE:
            chunk = audio_buffer[:BUFFER_SIZE]
            predictions = model.predict(chunk)
            if any(pred > 0.5 for pred in predictions.values()):  # adjust threshold as needed
                triggered = True
                # Reset model state to prevent multiple triggers
                model.reset()
                sd.sleep(100)  # give some time before exiting
                return
            audio_buffer = audio_buffer[BUFFER_SIZE:]  # drop processed chunk

    with sd.InputStream(callback=audio_callback,
                        channels=1, dtype='int16', samplerate=16000):
        while not triggered:
            sd.sleep(50)

    logging.debug("Wake word detected!")
