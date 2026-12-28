"""Recognize when a sentence is addressed to the assistant."""

import re
import unicodedata

from backend.core.config import settings

GREETINGS = {"oi", "ei", "ola", "ok", "e", "hey"}


def plain(phrase: str) -> str:
    letters = unicodedata.normalize("NFKD", phrase.casefold())
    letters = "".join(char for char in letters if not unicodedata.combining(char))
    return " ".join(re.findall(r"\w+", letters))


def addressed(sentence: str) -> str | None:
    """Return what follows the name, or None if the sentence does not start with it."""
    words = list(re.finditer(r"\w+", sentence))
    heard = [plain(word.group()) for word in words]
    name = plain(settings.agent_name).split()
    start = 1 if heard and heard[0] in GREETINGS and heard[:1] != name[:1] else 0
    end = start + len(name)
    if not name or heard[start:end] != name:
        return None
    return sentence[words[end - 1].end():].strip(" \t\n,.;:!?-–—…")


def spoken_command(phrase: str) -> str:
    """Drop the assistant's name around a phrase, as in "Atlas, cheguei"."""
    command = plain(addressed(phrase) or phrase)
    name = plain(settings.agent_name)
    return command.removesuffix(f" {name}") if name else command
