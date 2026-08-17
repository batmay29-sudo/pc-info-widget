"""Read Windows performance counters without spawning typeperf."""

from __future__ import annotations

import ctypes
from ctypes import POINTER, Structure, Union, byref, c_double, c_longlong, c_void_p
from ctypes.wintypes import DWORD, HANDLE, LPCWSTR, LPWSTR

PDH_FMT_DOUBLE = 0x00000200
ERROR_SUCCESS = 0
PDH_MORE_DATA = 0x800007D2

pdh = ctypes.WinDLL("pdh", use_last_error=True)


class _FmtValue(Union):
    _fields_ = [
        ("longValue", ctypes.c_long),
        ("doubleValue", c_double),
        ("largeValue", c_longlong),
        ("ansiStringValue", ctypes.c_char_p),
        ("wideStringValue", LPWSTR),
    ]


class PDH_FMT_COUNTERVALUE(Structure):
    _anonymous_ = ("value",)
    _fields_ = [("CStatus", DWORD), ("value", _FmtValue)]


class PDH_FMT_COUNTERVALUE_ITEM_W(Structure):
    _fields_ = [("szName", LPWSTR), ("FmtValue", PDH_FMT_COUNTERVALUE)]


pdh.PdhOpenQueryW.argtypes = [LPCWSTR, ctypes.c_void_p, POINTER(HANDLE)]
pdh.PdhOpenQueryW.restype = ctypes.c_uint
pdh.PdhAddEnglishCounterW.argtypes = [HANDLE, LPCWSTR, ctypes.c_void_p, POINTER(HANDLE)]
pdh.PdhAddEnglishCounterW.restype = ctypes.c_uint
pdh.PdhCollectQueryData.argtypes = [HANDLE]
pdh.PdhCollectQueryData.restype = ctypes.c_uint
pdh.PdhGetFormattedCounterArrayW.argtypes = [
    HANDLE,
    DWORD,
    POINTER(DWORD),
    POINTER(DWORD),
    ctypes.c_void_p,
]
pdh.PdhGetFormattedCounterArrayW.restype = ctypes.c_uint
pdh.PdhCloseQuery.argtypes = [HANDLE]
pdh.PdhCloseQuery.restype = ctypes.c_uint

THERMAL_COUNTER = r"\Thermal Zone Information(*)\Temperature"


class ThermalZoneReader:
    """Reusable PDH query for ACPI thermal-zone temperatures (Kelvin)."""

    def __init__(self) -> None:
        self._query = HANDLE()
        self._counter = HANDLE()
        self._ready = False

        if pdh.PdhOpenQueryW(None, None, byref(self._query)) != ERROR_SUCCESS:
            return
        status = pdh.PdhAddEnglishCounterW(
            self._query,
            THERMAL_COUNTER,
            None,
            byref(self._counter),
        )
        if status != ERROR_SUCCESS:
            pdh.PdhCloseQuery(self._query)
            return
        # First collect establishes the counter; values appear on the next read.
        pdh.PdhCollectQueryData(self._query)
        self._ready = True

    def read_celsius(self) -> float | None:
        if not self._ready:
            return None
        if pdh.PdhCollectQueryData(self._query) != ERROR_SUCCESS:
            return None

        buf_size = DWORD(0)
        item_count = DWORD(0)
        status = pdh.PdhGetFormattedCounterArrayW(
            self._counter,
            PDH_FMT_DOUBLE,
            byref(buf_size),
            byref(item_count),
            None,
        )
        if status not in {ERROR_SUCCESS, PDH_MORE_DATA} or buf_size.value == 0:
            return None

        buffer = ctypes.create_string_buffer(buf_size.value)
        status = pdh.PdhGetFormattedCounterArrayW(
            self._counter,
            PDH_FMT_DOUBLE,
            byref(buf_size),
            byref(item_count),
            buffer,
        )
        if status != ERROR_SUCCESS or item_count.value == 0:
            return None

        items = ctypes.cast(buffer, POINTER(PDH_FMT_COUNTERVALUE_ITEM_W))
        temps = []
        for index in range(item_count.value):
            kelvin = items[index].FmtValue.doubleValue
            celsius = kelvin - 273.15
            if -20 <= celsius <= 120:
                temps.append(celsius)

        if not temps:
            return None
        return round(max(temps), 1)

    def close(self) -> None:
        if self._ready:
            pdh.PdhCloseQuery(self._query)
            self._ready = False

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


_reader: ThermalZoneReader | None = None


def read_thermal_zone_celsius() -> float | None:
    global _reader
    if _reader is None:
        _reader = ThermalZoneReader()
    return _reader.read_celsius()
