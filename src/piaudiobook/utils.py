"""Utility functions for PiAudiobook."""

import re

from rapidfuzz import fuzz
from rapidfuzz import process

from piaudiobook.common import NUM_WORDS

def normalise_string(text: str) -> str:
    """Normalise a string for consistent searching.
    Args:
        text: The input string.
    Returns:
        The normalised string.
    """
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)  # remove punctuation
    text = re.sub(r"\s+", " ", text)     # collapse multiple spaces
    return text.strip()

def fuzzy_search(query: str, choices: list[str], limit: int = 5) -> list[tuple[str, int]]:
    """Perform a fuzzy search on a list of choices.
    Args:
        query: The search string.
        choices: The list of strings to search.
        limit: Maximum number of results to return.
    Returns:
        A list of tuples containing the matched string and its score.
    """
    def scorer(q, c, **kwargs):
        return max(fuzz.WRatio(q, c, **kwargs), fuzz.partial_ratio(q, c, **kwargs))
    query_norm = normalise_string(query)
    choices_norm = [normalise_string(c) for c in choices]

    matches = process.extract(
        query_norm,
        choices_norm,
        scorer=scorer,
        limit=limit
    )

    return matches

def words_to_number(words: str) -> float:
    """Convert a string of number words into a numeric value.
    Args:
        words: The input string (e.g. "one hundred twenty three").
    Returns:
        The numeric value (e.g. 123).
    """
    total = 0
    for word in words.split():
        word = normalise_string(word)
        if word in NUM_WORDS:
            total += NUM_WORDS[word]
    return total

def parse_time(time_str: str) -> int:
    """Convert a natural time string to seconds.
    Args:
        time_str: The time string (e.g. "1 hour 30 minutes", "half an hour").
    Returns:
        Tuple containing the time in seconds and the extracted time string.
    """
    time_str = time_str.lower()
    seconds = 0
    extracted_str = ""

    # hours
    h_match = re.search(r"([\w\s]+|\d+)\s*hours?", time_str)
    if h_match:
        val = h_match.group(1).strip()
        seconds += (words_to_number(val) if val.isalpha() else int(val)) * 3600
        extracted_str += h_match.group(0) + " "

    # minutes
    m_match = re.search(r"([\w\s]+|\d+)\s*minutes?", time_str)
    if m_match:
        val = m_match.group(1).strip()
        seconds += (words_to_number(val) if val.isalpha() else int(val)) * 60
        extracted_str += m_match.group(0)

    # handle 'half an hour'
    if "half an hour" in time_str:
        seconds += 1800

    return int(seconds), extracted_str.strip()
