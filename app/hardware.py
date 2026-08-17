"""CPU and GPU temperature readers with Windows-friendly fallbacks."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable

from app.lhm import read_lhm_temps
from app.system_tools import resolve_executable, run_hidden, run_powershell

# Probing spawns helper processes, so back off after a source proves unavailable.
PROBE_BACKOFF_SECONDS = 60.0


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


def _read_nvidia_gpu_temp_direct() -> float | None:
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


def _read_nvidia_gpu_temp_powershell() -> float | None:
    script = (
        "nvidia-smi --query-gpu=temperature.gpu "
        "--format=csv,noheader,nounits 2>$null | Select-Object -First 1"
    )
    result = run_powershell(script, timeout=5)
    if result is None or result.returncode != 0 or not result.stdout.strip():
        return None

    return _parse_float(result.stdout.strip().splitlines()[0])


def _read_cpu_temp_typeperf() -> float | None:
    typeperf = resolve_executable("typeperf")
    if typeperf is None:
        return None

    result = run_hidden(
        [str(typeperf), r"\Thermal Zone Information(*)\Temperature", "-sc", "1"],
        timeout=12,
    )
    if result is None or result.returncode != 0:
        return None

    temps = []
    for line in result.stdout.splitlines():
        match = re.search(r'"([0-9]+(?:\.[0-9]+)?)"\s*$', line.strip())
        if not match:
            continue
        kelvin = _parse_float(match.group(1))
        if kelvin is None:
            continue
        celsius = kelvin - 273.15
        if -20 <= celsius <= 120:
            temps.append(celsius)

    if not temps:
        return None
    return round(max(temps), 1)


def _read_cpu_temp_powershell() -> float | None:
    script = (
        "$samples = Get-Counter -Counter '\\Thermal Zone Information(*)\\Temperature' "
        "-ErrorAction SilentlyContinue | Select-Object -ExpandProperty CounterSamples; "
        "if ($samples) { "
        "  ($samples | ForEach-Object { $_.CookedValue - 273.15 } | Measure-Object -Maximum).Maximum "
        "}"
    )
    result = run_powershell(script, timeout=8)
    if result is None or result.returncode != 0 or not result.stdout.strip():
        return None

    celsius = _parse_float(result.stdout.strip().splitlines()[-1])
    if celsius is None or not (-20 <= celsius <= 120):
        return None
    return round(celsius, 1)


@dataclass
class _CachedReader:
    """Remembers the reader that worked so dead probes stop spawning processes."""

    readers: tuple[tuple[str, Callable[[], float | None]], ...]
    chosen: tuple[str, Callable[[], float | None]] | None = field(default=None)
    retry_after: float = 0.0

    def read(self) -> tuple[float | None, str | None]:
        if self.chosen is not None:
            name, reader = self.chosen
            value = reader()
            if value is not None:
                return value, name
            self.chosen = None

        if time.monotonic() < self.retry_after:
            return None, None

        for name, reader in self.readers:
            value = reader()
            if value is not None:
                self.chosen = (name, reader)
                return value, name

        self.retry_after = time.monotonic() + PROBE_BACKOFF_SECONDS
        return None, None


_cpu_reader = _CachedReader(
    readers=(
        ("Thermal Zone", _read_cpu_temp_typeperf),
        ("Thermal Zone", _read_cpu_temp_powershell),
    )
)

_gpu_reader = _CachedReader(
    readers=(
        ("nvidia-smi", _read_nvidia_gpu_temp_direct),
        ("nvidia-smi", _read_nvidia_gpu_temp_powershell),
    )
)

_lhm_retry_after = 0.0


def _read_lhm_throttled():
    """Query LibreHardwareMonitor, backing off while it isn't running."""
    global _lhm_retry_after

    if time.monotonic() < _lhm_retry_after:
        return None

    snapshot = read_lhm_temps()
    if snapshot.source is None:
        _lhm_retry_after = time.monotonic() + PROBE_BACKOFF_SECONDS
        return None

    return snapshot


def fetch_hardware() -> HardwareSnapshot:
    lhm = _read_lhm_throttled()
    cpu = lhm.cpu_c if lhm else None
    gpu = lhm.gpu_c if lhm else None
    sources = [lhm.source] if lhm and lhm.source else []

    if cpu is None:
        cpu, cpu_source = _cpu_reader.read()
        if cpu_source and cpu_source not in sources:
            sources.append(cpu_source)

    if gpu is None:
        gpu, gpu_source = _gpu_reader.read()
        if gpu_source and gpu_source not in sources:
            sources.append(gpu_source)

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
