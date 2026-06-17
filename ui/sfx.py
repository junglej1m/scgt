"""Thin wrapper to play UI sound effects at the user's configured volume."""
from core import asset_loader
from core import settings


def play(name: str) -> None:
    """Play a sound from assets/sounds/<name>. Silently no-ops if missing."""
    snd = asset_loader.sound(name)
    if snd is None:
        return
    try:
        snd.set_volume(settings.get("audio_volume", 0.8))
        snd.play()
    except Exception:
        pass


def click() -> None:
    play("click.wav")


def select() -> None:
    play("select.wav")


def back() -> None:
    play("back.wav")


def error() -> None:
    play("error.wav")
