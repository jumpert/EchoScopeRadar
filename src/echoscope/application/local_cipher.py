"""Local vault key, protected by Windows DPAPI or a user-only Unix file."""

import ctypes
import os
from pathlib import Path

from cryptography.fernet import Fernet


def _dpapi(value, *, decrypt=False):
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    buffer = ctypes.create_string_buffer(value)
    source = Blob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    result = Blob()
    method = (
        ctypes.windll.crypt32.CryptUnprotectData
        if decrypt
        else ctypes.windll.crypt32.CryptProtectData
    )
    if not method(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ValueError("No se pudo abrir la clave local de Windows para la bóveda.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def local_cipher(directory):
    if key := os.environ.get("ECHOSCOPE_MASTER_KEY"):
        return Fernet(key.encode())
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ("vault-key.dpapi" if os.name == "nt" else "vault-key")
    if path.exists():
        value = path.read_bytes()
        return Fernet(_dpapi(value, decrypt=True) if os.name == "nt" else value)
    key = Fernet.generate_key()
    value = _dpapi(key) if os.name == "nt" else key
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return local_cipher(directory)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(value)
    return Fernet(key)
