"""Hardware-optional vitals capture. Sensors never block triage."""

from abc import ABC, abstractmethod


class SensorProvider(ABC):
    name: str
    available: bool = False

    @abstractmethod
    def read(self) -> dict | None:
        raise NotImplementedError


class ManualSensorProvider(SensorProvider):
    name = "manual"
    available = True

    def read(self) -> dict | None:
        return None  # UI collects values


class NFCProvider(SensorProvider):
    name = "nfc"
    available = True

    def read(self) -> dict | None:
        return None  # identity only


class FutureBPProvider(SensorProvider):
    name = "bp_sensor"
    available = False

    def read(self) -> dict | None:
        return None


class FutureGlucoseProvider(SensorProvider):
    name = "glucose_sensor"
    available = False

    def read(self) -> dict | None:
        return None


class FutureTemperatureProvider(SensorProvider):
    name = "temperature_sensor"
    available = False

    def read(self) -> dict | None:
        return None


PROVIDERS = [
    ManualSensorProvider(),
    NFCProvider(),
    FutureBPProvider(),
    FutureGlucoseProvider(),
    FutureTemperatureProvider(),
]
