import os
from typing import Dict, Optional
import pygame


def _assets_dir() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "assets")


_image_cache: Dict[str, pygame.Surface] = {}
_sound_cache: Dict[str, Optional[pygame.mixer.Sound]] = {}


def image(name: str, convert_alpha: bool = True) -> Optional[pygame.Surface]:
    if name in _image_cache:
        return _image_cache[name]
    path = os.path.join(_assets_dir(), "images", name)
    if not os.path.isfile(path):
        return None
    try:
        surf = pygame.image.load(path)
        surf = surf.convert_alpha() if convert_alpha else surf.convert()
        _image_cache[name] = surf
        return surf
    except pygame.error:
        return None


def image_scaled(name: str, size: tuple, convert_alpha: bool = True) -> Optional[pygame.Surface]:
    key = "{}@{}x{}".format(name, size[0], size[1])
    if key in _image_cache:
        return _image_cache[key]
    base = image(name, convert_alpha)
    if base is None:
        return None
    scaled = pygame.transform.smoothscale(base, size)
    _image_cache[key] = scaled
    return scaled


def sound(name: str) -> Optional[pygame.mixer.Sound]:
    if name in _sound_cache:
        return _sound_cache[name]
    path = os.path.join(_assets_dir(), "sounds", name)
    if not os.path.isfile(path):
        _sound_cache[name] = None
        return None
    try:
        snd = pygame.mixer.Sound(path)
        _sound_cache[name] = snd
        return snd
    except pygame.error:
        _sound_cache[name] = None
        return None


def font_path(name: str) -> str:
    return os.path.join(_assets_dir(), "fonts", name)


def clear_cache() -> None:
    _image_cache.clear()
    _sound_cache.clear()
