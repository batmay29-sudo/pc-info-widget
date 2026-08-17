"""Read CPU/GPU temps from LibreHardwareMonitor or OpenHardwareMonitor WMI."""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.system_tools import run_powershell

CPU_NAME_PRIORITY = (
    "cpu package",
    "core max",
    "core average",
    "cpu core",
    "tctl",
    "tdie",
    "cpu",
)

GPU_NAME_PRIORITY = (
    "gpu core",
    "gpu hotspot",
    "gpu hot spot",
    "gpu memory junction",
    "gpu",
)

LHM_QUERY_SCRIPT = r"""
$namespaces = @('root\LibreHardwareMonitor', 'root\OpenHardwareMonitor')
$sensors = @()

foreach ($ns in $namespaces) {
    $batch = Get-CimInstance -Namespace $ns -ClassName Sensor -ErrorAction SilentlyContinue |
        Where-Object {
            ($_.SensorType -eq 'Temperature' -or $_.SensorType -eq 3) -and $null -ne $_.Value
        }
    if ($batch) {
        $sensors = @($batch)
        break
    }
}

$result = @()
foreach ($sensor in $sensors) {
    $result += [ordered]@{
        Name = [string]$sensor.Name
        Value = [double]$sensor.Value
        Parent = [string]$sensor.Parent
    }
}

$result | ConvertTo-Json -Compress
"""


@dataclass
class LhmSnapshot:
    cpu_c: float | None
    gpu_c: float | None
    source: str | None


def _pick_sensor(
    sensors: list[dict],
    priorities: tuple[str, ...],
    parent_hint: str | None = None,
) -> float | None:
    if not sensors:
        return None

    scoped = sensors
    if parent_hint:
        scoped = [
            sensor
            for sensor in sensors
            if parent_hint.lower() in str(sensor.get("Parent", "")).lower()
        ] or sensors

    lowered = {
        str(sensor.get("Name", "")).lower(): float(sensor["Value"])
        for sensor in scoped
        if sensor.get("Value") is not None
    }

    for name in priorities:
        for sensor_name, value in lowered.items():
            if name in sensor_name:
                return round(value, 1)

    return None


def read_lhm_temps() -> LhmSnapshot:
    result = run_powershell(LHM_QUERY_SCRIPT, timeout=8)
    if result is None:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    if result.returncode != 0 or not result.stdout.strip():
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    if isinstance(payload, dict):
        sensors = [payload]
    elif isinstance(payload, list):
        sensors = payload
    else:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    cpu = _pick_sensor(sensors, CPU_NAME_PRIORITY, parent_hint="cpu")
    gpu = _pick_sensor(sensors, GPU_NAME_PRIORITY, parent_hint="gpu")

    if cpu is None and gpu is None:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    return LhmSnapshot(cpu_c=cpu, gpu_c=gpu, source="LibreHardwareMonitor")
