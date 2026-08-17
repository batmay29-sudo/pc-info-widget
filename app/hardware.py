"""CPU and GPU temperature readers with Windows-friendly fallbacks."""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.lhm import read_lhm_temps
from app.pdh import read_thermal_zone_celsius
from app.system_tools import resolve_executable, run_hidden

LHM_RETRY_SECONDS = 60.0


@dataclass
class HardwareSnapshot:
    cpu_c: float | None
    gpu_c: float | None
    source: str | None = None


def _parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value.strip().strip('"'))
    except ValueError:
        return None


def _read_nvidia_gpu_temp() -> float | None:
    nvidia_smi = resolve_executable("nvidia-smi")
    if nvidia_smi is None:
        return None

    result = run_hidden(
        [
            str(nvidia_smi),
            "--query-gpu=temperature.gpu",
            "--format=csv,noheader,nounits",
        ],
        timeout=5,
    )
    if result is None or result.returncode != 0 or not result.stdout.strip():
        return None

    return _parse_float(result.stdout.strip().splitlines()[0])


_lhm_retry_after = 0.0
_skip_lhm = False
_skip_nvidia = False


def fetch_hardware() -> HardwareSnapshot:
    global _lhm_retry_after, _skip_lhm, _skip_nvidia

    cpu = None
    gpu = None
    sources: list[str] = []

    if not _skip_lhm and time.monotonic() >= _lhm_retry_after:
        lhm = read_lhm_temps()
        if lhm.source is None:
            try:
                import wmi  # type: ignore  # noqa: F401
            except ImportError:
                _skip_lhm = True
            else:
                _lhm_retry_after = time.monotonic() + LHM_RETRY_SECONDS
        else:
            cpu = lhm.cpu_c
            gpu = lhm.gpu_c
            sources.append(lhm.source)

    if cpu is None:
        cpu = read_thermal_zone_celsius()
        if cpu is not None:
            sources.append("Thermal Zone")

    if gpu is None and not _skip_nvidia:
        if resolve_executable("nvidia-smi") is None:
            _skip_nvidia = True
        else:
            gpu = _read_nvidia_gpu_temp()
            if gpu is not None:
                sources.append("nvidia-smi")

    return HardwareSnapshot(
        cpu_c=cpu,
        gpu_c=gpu,
        source=" + ".join(sources) if sources else None,
    )


def celsius_to_fahrenheit(value: float) -> float:
    return (value * 9.0 / 5.0) + 32.0


def format_temp(value_c: float | None, unit: str = "celsius") -> str:
    if value_c is None:
        return "N/A"

    if unit.lower() in {"f", "fahrenheit"}:
        return f"{celsius_to_fahrenheit(value_c):.0f}°F"

    return f"{value_c:.0f}°C"
