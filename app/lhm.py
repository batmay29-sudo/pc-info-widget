"""Read CPU/GPU temps from LibreHardwareMonitor via WMI (no PowerShell)."""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass
class LhmSnapshot:
    cpu_c: float | None
    gpu_c: float | None
    source: str | None


def _pick_sensor(
    sensors: list,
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
            if parent_hint.lower() in str(getattr(sensor, "Parent", "")).lower()
        ] or sensors

    lowered = {
        str(getattr(sensor, "Name", "")).lower(): float(sensor.Value)
        for sensor in scoped
        if getattr(sensor, "Value", None) is not None
    }

    for name in priorities:
        for sensor_name, value in lowered.items():
            if name in sensor_name:
                return round(value, 1)

    return None


def read_lhm_temps() -> LhmSnapshot:
    """Requires LibreHardwareMonitor running *and* the optional `wmi` package."""
    try:
        import wmi  # type: ignore
    except ImportError:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    sensors = []
    for namespace in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
        try:
            connection = wmi.WMI(namespace=namespace)
            sensors = [
                sensor
                for sensor in connection.Sensor()
                if str(getattr(sensor, "SensorType", "")).lower() == "temperature"
                and getattr(sensor, "Value", None) is not None
            ]
        except Exception:
            sensors = []
        if sensors:
            break

    if not sensors:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    cpu = _pick_sensor(sensors, CPU_NAME_PRIORITY, parent_hint="cpu")
    gpu = _pick_sensor(sensors, GPU_NAME_PRIORITY, parent_hint="gpu")
    if cpu is None and gpu is None:
        return LhmSnapshot(cpu_c=None, gpu_c=None, source=None)

    return LhmSnapshot(cpu_c=cpu, gpu_c=gpu, source="LibreHardwareMonitor")
