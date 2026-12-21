export const SensorProviders = {
  ManualSensorProvider: { name: "manual", available: true },
  NFCProvider: { name: "nfc", available: typeof window !== "undefined" && "NDEFReader" in window },
  FutureBPProvider: { name: "bp_sensor", available: false },
  FutureGlucoseProvider: { name: "glucose_sensor", available: false },
  FutureTemperatureProvider: { name: "temperature_sensor", available: false },
};
