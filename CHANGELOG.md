# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [2.0.0] — 2026-12-07

Findings from running a 12 kW unit under Home Assistant control from
October to December 2026, including its first frost. The README has a new
section on them: "What we learned running a 12 kW unit".

### Breaking

- `sensor.hp_water_flow` is now in **L/min** (was m³/h). The register is
  in 0.1 m³/h steps; L/min is what installers quote. HA will report a
  statistics unit change (Developer Tools → Statistics); older history stays
  in m³/h. If you set a display unit on the entity, check that templates
  still see L/min.
- `binary_sensor.hp_cooling_cycle_4_way_valve` is renamed
  `binary_sensor.hp_4_way_valve_energized`: the valve is energized while
  **heating**, not cooling.
- `sensor.hp_electrical_power` is now **40 W per Hz**, no offset (was
  50 W/Hz + 80 W, ~30 % high), with 6 W standby and 27 W zone-on idle from
  the ErP fiche. Power, energy and COP change from the upgrade on.
- Zone limits (registers 12–15) read whole degrees: 75 °C, not 7.5 °C.
- The target operation mode is read from register **102**. Version 1.0 read
  101, which holds protection codes P81–P96.

### Added

- Fault registers 92–95 and 98–101 (E33–E96, P33–P96). The E/P alerts now
  cover all 192 codes, and `sensor.hp_fault_codes` lists the active ones
  ("E03, P17" or "No faults").
- Register 3, on/off control without thermostat (`sensor.hp_on_off_control_without_thermostat`,
  readable as `sensor.hp_on_off_control_text`), and
  `binary_sensor.hp_follows_own_weather_curve`. This setting (SINGLE ZONE
  OPERATION in the installer menu) decides whether the unit follows 2107 at
  all.
- `input_boolean.hp_setpoint_control`: when on, HA re-writes 2107 whenever
  the readback disagrees for 2 minutes and retries every 15 minutes (a write
  can be lost silently). When off, the setpoint slider mirrors the unit, so
  installing the package writes nothing.
- `binary_sensor.hp_setpoint_control_blocked` and a notification when HA
  should own 2107 but the unit ignores it.
- `switch.heat_pump_heating` (zone on/off through 2101, counting 1 and 3 as
  on) for a `generic_thermostat`; example in the README.
- `sensor.hp_actual_operation` (103) and `sensor.hp_auto_mode_choice` (102),
  `binary_sensor.hp_actually_cooling` / `hp_auto_chose_cooling`, and
  `automation.hp_unexpected_cooling_warning` for Auto mode cooling by
  itself into underfloor heating.
- Read-only holding registers 2104 (function B, never write), 2106 (zone 1
  cooling setpoint), 2108/2109 (Auto-mode setpoints).
- `sensor.hp_electrical_energy_total`, daily heat and electricity utility
  meters, `sensor.hp_cop_today`, `sensor.hp_runtime_today` and
  `sensor.hp_runtime_hours_counter` (a total_increasing counter, so
  long-term statistics give the daily runtime).
- `automation.hp_water_flow_low_warning`, which ignores the unit's own pump
  turn-down to 70 % at low compressor speed.
- A `unique_id` on every entity, so they can be renamed in the UI.
- Dashboard sample: warning banners (faults, setpoint blocked, cooling on its
  own), fault codes, operation mode, setpoint control and heating switch,
  daily figures. The COP graph is a built-in statistics graph instead of
  `apexcharts-card`.
- `tools/dump_registers.py` reads every register the package uses and prints
  what a working unit shows next to each value.

### Fixed

- The README's "two captains" section blamed the Jan-module for ignored
  2107 writes. It is the unit's own weather curve, switched off with SINGLE
  ZONE OPERATION = 0 on the display.
- Register 56 (TOut) is documented as tracking the measured outlet, not a
  target.
- `binary_sensor.hp_heating_mode_effective` / `hp_cooling_mode_effective`
  come from the HVAC mode (2100). Register 9 reads a constant 4355
  whatever the mode, so in 1.0 both were always on.
- Delta T, heating power and the compressor-running sensor no longer
  produce spikes or fake starts when one Modbus read drops out.
- Where the Adlar manual's scales are wrong (pump PWM 62/63, curve
  setpoints 66/67, the 101/102 slip, the 4-way valve), the package comments
  and a README table say what the unit actually sends.

### Removed

- The "two captains" workaround advice and the claim that COP stays
  unavailable on units with registers 74/75 at 0.

## [1.0.0] — 2026-05-09

### Added

- Initial release.
- Supported models: Adlar Castra Aurora III Pro 7 kW, 9 kW, and 12 kW
  (R290). All share the same Modbus register map.
- 45+ sensors covering full register map from official Adlar Modbus
  documentation (water/refrigerant temperatures, hydraulics, compressor,
  electrical values, valve states, system pressures, error codes).
- Bidirectional control:
  - Zone 1 heating setpoint (register 2107)
  - DHW setpoint and on/off (registers 2102, 2105)
  - Room temperature setpoint (register 2114)
  - HVAC mode select (register 2100)
  - Zone control select (register 2101)
  - Silent mode select (register 2103, bits 4-5)
  - Forced electrical heater toggle (register 2103, bit 3)
- Calculated sensors:
  - DeltaT, thermal power, electrical power (apparent), live COP
  - Pressure delta, outlet-ambient delta
  - HVAC mode and zone control text representations
- Counters: compressor starts, defrost cycles
- Utility meters: starts per hour, defrosts per day
- History stats: runtime, defrost time, DHW time over 24h
- Notifications: water pressure too high, E-errors, P-errors
- Comprehensive README with installation, troubleshooting, and caveats
- Diagnostic Python script for verifying register behavior
- Sample Lovelace dashboard (`dashboard_section_sample.yaml`) covering
  all integration entities, with screenshots in the README

### Known issues

- **AC voltage (register 74) and AC current (register 75) return 0 on at
  least some Aurora III Pro firmware revisions**, even with the compressor
  running. Documented in README under "Important Caveats". As a result,
  `sensor.hp_electrical_power` and `sensor.hp_cop` will not return values
  on affected units. Registers are kept in the package on the assumption
  that a future Adlar firmware update may enable them, or that some unit
  revisions do support them. Workaround: install an external kWh meter.
