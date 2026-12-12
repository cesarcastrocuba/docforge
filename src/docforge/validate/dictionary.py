"""Optional local Hunspell dictionaries for sentence-initial evidence checks.

The system library handles affix rules, so ordinary inflections do not become
invented-name errors. No Python dependency, subprocess, or network is needed.
"""

from __future__ import annotations

import ctypes
import os
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterator, Optional

DICTIONARY_DIRS = (Path('/usr/share/hunspell'), Path('/usr/share/myspell/dicts'))
LANGUAGES = {'en': ('en_US', 'en_GB'), 'es': ('es_ES', 'es_ANY', 'es')}


@lru_cache(maxsize=1)
def _library():
    for name in ('libhunspell-1.7.so.0', 'libhunspell-1.6.so.0', 'libhunspell.dylib', 'hunspell.dll'):
        try:
            library = ctypes.CDLL(name)
            library.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
            library.Hunspell_create.restype = ctypes.c_void_p
            library.Hunspell_destroy.argtypes = [ctypes.c_void_p]
            library.Hunspell_destroy.restype = None
            library.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            library.Hunspell_spell.restype = ctypes.c_int
            library.Hunspell_get_dic_encoding.argtypes = [ctypes.c_void_p]
            library.Hunspell_get_dic_encoding.restype = ctypes.c_char_p
            return library
        except (OSError, AttributeError):
            continue
    return None


@contextmanager
def common_words(language: str) -> Iterator[Optional[Callable[[str], bool]]]:
    """Yield a lowercase spelling predicate, or None if the dictionary is unavailable."""
    code = language.lower().replace('_', '-').split('-')[0]
    pair = next(((directory / f'{locale}.aff', directory / f'{locale}.dic')
                 for directory in DICTIONARY_DIRS for locale in LANGUAGES.get(code, ())
                 if (directory / f'{locale}.aff').is_file() and (directory / f'{locale}.dic').is_file()), None)
    library = _library() if pair else None
    if library is None or pair is None:
        yield None
        return
    handle = library.Hunspell_create(os.fsencode(pair[0]), os.fsencode(pair[1]))
    if not handle:
        yield None
        return
    try:
        encoding = (library.Hunspell_get_dic_encoding(handle) or b'UTF-8').decode('ascii')

        def contains(word: str) -> bool:
            try:
                encoded = word.lower().replace('’', "'").encode(encoding)
            except (UnicodeError, LookupError):
                return False
            return library.Hunspell_spell(handle, encoded) != 0

        yield contains
    finally:
        library.Hunspell_destroy(handle)
