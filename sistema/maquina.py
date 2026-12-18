"""ID estável desta instalação.

É a mesma ideia usada no Sistema do Mercadinho: junta MachineGuid do Windows,
número de série do volume do sistema, MAC e arquitetura, e resume num código
legível (ex.: `12AB-34CD-...`). Serve para a chave do banco e para o suporte
identificar o cliente.

Trocar de computador ou reinstalar o Windows muda o ID — por desenho.
"""

from __future__ import annotations

import hashlib
import os
import platform
import uuid


def _machine_guid() -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SOFTWARE\Microsoft\Cryptography', 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as chave:
            return str(winreg.QueryValueEx(chave, 'MachineGuid')[0])
    except Exception:
        return ''


def _serial_volume() -> str:
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        serial = ctypes.c_uint32()
        ok = kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(os.environ.get('SystemDrive', 'C:') + '\\'),
            None, 0, ctypes.byref(serial), None, None, None, 0)
        return f'{serial.value:08X}' if ok else ''
    except Exception:
        return ''


def maquina_id() -> str:
    """ID estável da instalação (muda se trocar de PC ou reinstalar o Windows)."""
    partes = [
        _machine_guid(),
        _serial_volume(),
        f'{uuid.getnode():012X}',
        platform.machine().upper(),
    ]
    digest = hashlib.sha256('|'.join(partes).encode('utf-8')).hexdigest().upper()[:20]
    return '-'.join(digest[i:i + 4] for i in range(0, 20, 4))
