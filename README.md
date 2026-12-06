# Adlar Aurora III Pro — Home Assistant Modbus Integration

Complete Home Assistant integration for the **Adlar Castra Aurora III Pro** heat pump (R290 series, 7 kW, 9 kW, and 12 kW models) via a Modbus TCP-to-RTU gateway. Provides full read access to all internal sensors and bidirectional control over key parameters.

Version 2.0 adds what we learned from running a 12 kW unit under Home Assistant control through its first autumn and frost (October–December 2026). It covers how to make the unit actually follow Home Assistant's water setpoint, register map corrections, and measured behaviour (power, flow, defrost, maximum output in frost). See [What we learned running a 12 kW unit](#what-we-learned-running-a-12-kw-unit) and the [CHANGELOG](CHANGELOG.md).

> ⚠️ **This is a community integration, not an official Adlar product.** Use at your own risk. Modifying the Modbus bus on your heat pump may affect your warranty — check with Adlar support first.

## Features

- **70+ register sensors** covering all aspects of the heat pump:
  - Water and refrigerant circuit temperatures (inlet, outlet, buffer, DHW tank, discharge, suction, EXV outlet, ambient, coil)
  - Hydraulics (water flow in L/min, outlet pressure, pump PWM)
  - Compressor (target & actual frequency, phase current, EEV opening, fan RPM)
  - Electrical (DC bus voltage; AC voltage/current where the firmware fills them)
  - System pressures (high/low side in kPa)
  - Status bits (defrost, anti-freezing, oil return, disinfection)
  - Climate curve outputs, valve positions, configuration (thermostat type, on/off control mode, emitter type)
  - **All 192 fault codes**, decoded into one readable sensor (`sensor.hp_fault_codes`, e.g. "E03, P17")
  - What the unit is actually doing (heating, cooling, standby) and what Auto mode has chosen
- **Calculated values**:
  - DeltaT, heating and cooling power (kW, from flow × ΔT)
  - Estimated electrical power from compressor frequency (40 W/Hz, fitted against the house's electricity meter), energy total and live COP
  - Daily heat, daily electricity and daily COP
  - Pressure delta, outlet-ambient delta
- **Bidirectional control**:
  - Zone 1 water setpoint (2107), with an opt-in mode that re-writes it until the unit's readback matches
  - Heating on/off switch for a Home Assistant thermostat (zone control, 2101)
  - DHW setpoint and on/off, room temperature setpoint
  - HVAC mode (heating/cooling/auto), zone control, silent mode
  - Forced electrical heater
- **Counters and history**: compressor starts (per hour), defrost cycles (per day), runtime (today, as a long-term counter, last 24 h), defrost time, DHW time
- **Alerts** (persistent notifications): water pressure too high, low water flow, any E/P fault code, the unit cooling on its own in Auto, and the unit ignoring Home Assistant's setpoint

## Hardware Requirements

| Component | Notes |
|---|---|
| Adlar Castra Aurora III Pro | 7 kW, 9 kW, or 12 kW R290 model |
| Waveshare RS232/485 to WiFi/ETH (B) | Modbus TCP-to-RTU gateway, ~€30 |
| 2× shielded twisted pair wire | For RS485 A/B, plus optionally GND |
| 12V DC power supply (for non-PoE Waveshare) | 5.5/2.1mm jack |

The Waveshare unit is connected in **parallel** to the existing Jan-module on the heat pump's internal RS485 communication bus. RS485 is a multi-drop bus, so adding another listener/master is electrically supported.

## Wiring

The Waveshare connects to the **MODBUS A / B / GND** screw terminals on the Jan-module. These are the same RS485 pair the Jan itself uses to talk to the heat pump's main board, so you are simply tapping in as an additional node on the bus.

| Waveshare terminal | Jan-module terminal | Notes |
|---|---|---|
| `A` | `MODBUS A` | RS485 differential A |
| `B` | `MODBUS B` | RS485 differential B |
| `GND` | `MODBUS GND` | Optional but strongly recommended for noise immunity |
| `6-36V` + `GND` | — | Power input (use a 12V DC supply, or PoE if you have the PoE variant) |
| `PE` | — | Protective earth, leave disconnected unless your installation calls for it |

Use a single shielded twisted pair for A/B (don't split A and B across different pairs — it will pick up noise and you'll see frame decode errors). Add a third conductor for GND if you have one.

### Jan-module — terminal layout

The lower terminal block on the Jan-module exposes the MODBUS bus. Wire into the three terminals labelled `A`, `B`, `GND` under "MODBUS":

![Jan-module showing the MODBUS A/B/GND screw terminals on the lower terminal block](images/jan_module.jpg)

### Waveshare RS232/485 to WiFi/ETH (B) — terminal layout

The green plug on the right side carries (top to bottom) `PE`, `B`, `A`, `6-36V` (power +), `GND`. Power can also be supplied via the DC barrel jack:

![Waveshare RS232/485 to WiFi/ETH (B) gateway showing the PE/B/A/6-36V/GND terminal block](images/waveshare_module.jpeg)

> ⚠️ Always make wiring changes with the heat pump and Waveshare powered off. Double-check A/B polarity before powering back on — swapping A and B is the most common cause of "no response" or frame decode errors.

## Waveshare Gateway Configuration

Connect to the Waveshare's web interface (default `http://10.10.100.254` in AP mode, `admin`/`admin`) and configure:

### UART Settings
- **Mode**: Modbus TCP <=> Modbus RTU
- **Baud rate**: 9600
- **Data bits**: 8
- **Parity**: None
- **Stop bits**: 2 (important — not 1)
- **Baud rate adaptive (RFC2117)**: Disable

### Network Settings
- **Mode**: Server
- **Protocol**: TCP
- **Port**: 8899
- **TCP Timeout**: 300
- **Max TCP connections**: 4
- **Password authentication**: Disable

### WiFi Settings
- Set to **STA mode** with your home WiFi credentials
- Use **DHCP** but assign a static IP reservation in your router

### Other
- **MQTT**: Disable
- **Ethernet ports**: Disable (unless you're using Ethernet)

## Installation

### 1. Configure Home Assistant packages

If you don't already use packages, add this to your `configuration.yaml`:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

### 2. Place the package file

```bash
mkdir -p /config/packages
cp adlar_heatpump.yaml /config/packages/
```

### 3. Update the IP address

Open `adlar_heatpump.yaml` and replace `10.57.16.59` with your Waveshare's IP address.

### 4. Validate and restart

In HA: **Developer Tools → YAML → Check Configuration**

If green, restart Home Assistant. Within a minute you should see `sensor.hp_*` entities populated with live values.

Installing the package does not change anything on the heat pump. The water setpoint slider first copies whatever the unit has, and Home Assistant only takes over the setpoint once you turn on `input_boolean.hp_setpoint_control` (see [Controlling the heat pump](#controlling-the-heat-pump-from-home-assistant)).

### Upgrading from 1.x

Read the [CHANGELOG](CHANGELOG.md) first. In short:

- `sensor.hp_water_flow` is now in **L/min** instead of m³/h. HA will offer to fix the long-term statistics unit (Developer Tools → Statistics); older history stays in m³/h.
- `binary_sensor.hp_cooling_cycle_4_way_valve` is now `binary_sensor.hp_4_way_valve_energized` (it means heating, not cooling).
- Electrical power is 40 W/Hz instead of 50 W/Hz + 80 W, so power, energy and COP change from the upgrade on.
- The zone limits (registers 12–15) now read whole degrees (75 °C instead of 7.5 °C).
- Every entity now has a `unique_id`, so you can rename them in the UI.

## Sample dashboard

A ready-to-use **section** is provided in [dashboard_section_sample.yaml](dashboard_section_sample.yaml). It is a single section, not a whole view/page, and is meant to be dropped into an existing **Sections**-layout view on your dashboard. It groups all the integration's entities into logical cards: a status banner, warnings that only show when something is wrong, a bidirectional thermal-power gauge, water pressure / electrical power gauges, live status, mode and setpoint controls, DHW, status indicators, refrigerant circuit, hydraulics, compressor & electrical, and 24-hour history graphs.

### How to use it

1. Open your dashboard, click the **pencil (edit)** icon, then **+ Add view** (or open an existing view) and choose **Sections** as the view layout.
2. With the view open in edit mode, click the **three-dots menu → Edit dashboard configuration** (or, on older HA versions, "Raw configuration editor").
3. Find the view you just created in the YAML and paste the contents of `dashboard_section_sample.yaml` as a new entry under that view's `sections:` list. The pasted block already includes its own `cards:` and `column_span: 4`, so it slots in directly.
4. Save and exit edit mode.

> ⚠️ **HACS dependency:** the bidirectional thermal-power gauge at the top of the section uses [`gauge-card-pro`](https://github.com/benjamin-dcs/gauge-card-pro). Install it from HACS first (HACS → Frontend → Search "Gauge Card Pro") or that card will render as "Custom element doesn't exist: gauge-card-pro". The rest of the section uses only built-in cards and works without HACS.

![Dashboard top: live status, gauges, setpoint and mode controls](images/dashboard_1.png)
![Dashboard middle: status, refrigerant circuit, hydraulics, compressor, water temperature graph](images/dashboard_2.png)
![Dashboard graphs: power & flow, COP, refrigerant pressures](images/dashboard_3.png)
![Dashboard bottom: water pressure history and statistics](images/dashboard_4.png)

> ℹ️ The screenshots show version 1.0 of the section. Version 2.0 adds the warning banners, the fault codes, the on/off control mode and the setpoint control switch. The COP graph is now a built-in statistics graph.

The dashboard relies on the `input_number` and `input_boolean` helpers defined in the package (target setpoint, setpoint control, DHW target, room temp target, DHW enabled, forced electric heater) — these are created automatically when the package is loaded.

## Controlling the heat pump from Home Assistant

Two settings decide who is in charge: what sets the **water temperature**, and what decides **when to heat**.

### Why writes to 2107 are ignored, and how to fix it

Register `2107` (zone 1 water setpoint) accepts a write and even reads it back, but the unit can still ignore it completely. We saw 2107 read back 25 °C while the unit made 35 °C water. Version 1.0 of this README blamed the Jan-module. That was wrong: the unit follows **its own weather curve**.

What decides it is an installer setting on the display, **Installer Level > System Parameter > TEMP.TYPE SET > SINGLE ZONE OPERATION**, readable as input register `3` (`sensor.hp_on_off_control_text`):

| Value | Water temperature target | When it switches on/off |
|---:|---|---|
| 0 | Set water temperature (**2107**) | by water temperature |
| 1 | The unit's weather curve (ignores 2107) | by water temperature |
| 2 | Set water temperature (**2107**) | by the room setpoint (2114) and the display's room sensor |
| 3 | The unit's weather curve (ignores 2107) | by the room setpoint (2114) and the display's room sensor |

The unit we tested came set to **1**. `binary_sensor.hp_follows_own_weather_curve` shows whether yours ignores 2107. Registers 1–9 are read-only over Modbus, so this can only be changed on the display.

About the unit's own curve:

- It is chosen on the display under **Weather Temperature Curve Set** (A-H = zone 1 heating, A-C = zone 1 cooling): presets 1–8 or 9 = custom curve (two points). The user menu (Menu > User Control > Weather Compensation) offers the same choice, but no "off".
- **ZONE1 HEAT-TYPE** (register `35`) picks the table. *Radiator* uses the high-temperature table, where preset 8 gives 35–40 °C water (37 °C at 1–7 °C outside, 36 °C at 8–15 °C, 35 °C above). *Floor heating* uses the low-temperature table (preset 8 = 24–27 °C). A unit set to radiator on an underfloor system runs hotter water than it needs.
- Register `67` shows what the curve asks for, even when the unit follows 2107. Register `56` ("target outlet TOut") is **not** a target: it tracks the measured outlet temperature, idle or running.

### Handing the water temperature to Home Assistant

1. Set `input_number.hp_setpoint_target` to the temperature you want first. Until step 2 it mirrors the unit's 2107, which may hold an old value.
2. Turn on `input_boolean.hp_setpoint_control`. From then on Home Assistant re-writes 2107 whenever the readback disagrees for 2 minutes, and retries every 15 minutes. A write can be lost without any error: one sent during an HA restart never landed.
3. Set SINGLE ZONE OPERATION to **0** on the display.
4. Check it during a run: the compressor should stop with the outlet about 2 K above your setpoint, not carry on to the curve's temperature. `binary_sensor.hp_setpoint_control_blocked` (and a notification) flags it after 10 minutes if the unit still follows its curve or 2107 does not take the value.

To go back: SINGLE ZONE OPERATION to 1, then `hp_setpoint_control` off.

How the unit behaves on a fixed setpoint (12 kW, mild weather):

- It **stops about 2.3 K above** the setpoint and **restarts about 5 K below** it.
- **Low setpoints short-cycle.** At 30–31 °C and ~10 °C outside it ran ~5 minutes on and ~11 off. Each start ramps from 40 to 60 Hz in 2 minutes, and at a fixed flow of ~20 L/min the outlet overshoots within ~4 minutes. The unit's minimum output (~3.5–4.5 kW at 22–26 Hz) was above what the house needed. At 33 °C it ran in long cycles. Find your own floor; it depends on the emitters and the house.
- When the water reaches the setpoint the unit throttles to ~27 Hz and drops the pump to its RUN-PWMout (70 %), so the flow falls to ~15 L/min. The low-flow alert in the package allows for that.

### The unit does not regulate on room temperature

With SINGLE ZONE OPERATION 0 or 1 the unit heats whenever the zone is on, whatever the room setpoint `2114` says. We tested it: the room was 0.6 °C above 2114, and the compressor started at ~60 Hz within 2 minutes. The manual's "the curve never heats when the room is warm enough" only applies to values 2 and 3. Those regulate on the room sensor **in the display**, so they only make sense if the display hangs somewhere representative. There is no register to send the unit a room temperature from Home Assistant. The thermostat types in register `1` are wired on/off contacts.

So let Home Assistant decide **when** to heat. `switch.heat_pump_heating` turns zone 1 on and off through register `2101`, and a `generic_thermostat` on a room sensor of your choice drives it:

```yaml
climate:
  - platform: generic_thermostat
    name: House
    heater: switch.heat_pump_heating
    target_sensor: sensor.living_room_temperature   # your room sensor
    min_temp: 16
    max_temp: 24
    target_temp_step: 0.5
    precision: 0.1
    cold_tolerance: 0.3
    hot_tolerance: 0.3
    min_cycle_duration:
      minutes: 30
```

The switch counts both `1` (Zone 1 on) and `3` (All on) as on. After an installer change the unit was seen setting 2101 from 3 to 1 by itself. A switch that only knew 3 then showed "off" while the zone was on, and the thermostat could no longer switch it off.

### Auto mode can cool on its own

In **Auto** the unit cools by itself above **AUTO COOL MIN T4** (Installer Level > Auto Mode Set; 25 °C outside on the unit we saw). It uses its cooling curve there (16 °C water at 25 °C outside down to 10 °C at 35 °C) and holds cooling setpoints of 8 °C (`2106`) and 5 °C (`2108`, Auto). With **Dew Point Control** off (as it came), that water can condense on underfloor heating. Unless you want cooling and have dew-point protection sorted, use **Heating** mode. `automation.hp_unexpected_cooling_warning` alerts when the unit cools without Cooling being selected.

## What we learned running a 12 kW unit

Observed on one Aurora III Pro 12 kW, three-phase, October–December 2026, with underfloor heating and radiators on one water circuit. Figures marked 12 kW may differ on the 7 and 9 kW models; please report what yours does.

### Electrical power and COP

- **Registers 74/75 (AC voltage/current) still read 0**, so this package estimates electrical power from compressor frequency.
- **40 W per Hz, no offset** (12 kW). This was fitted from the step in whole-house power at 20 clean compressor starts and stops (29–66 Hz, 6–20 °C outside; R² 0.95, ±115 W). Version 1.0's 50 W/Hz + 80 W read ~30 % high.
- The unit's own **Energy Information** page (Menu > Information > Energy Information; enable it under Installer Level > Special Function Set) agreed: 2.5 kW at 64 Hz. It shows live power, heat and COP, plus hourly and daily history, but none of it is in the Modbus register map.
- **The estimate reads low at high speed in the cold.** Checked against the house meter on nights without solar: right at 41 Hz / +8 °C, **+11 %** at 71 Hz / +1 °C, **+15–16 %** at 85–90 Hz / −1 °C. About 11 W per Hz above 40 Hz reproduces those nights. It is not in the package yet, so COP on cold days reads 10–15 % optimistic.
- **Heat** comes from flow × ΔT, and the flow register is coarse (0.1 m³/h steps). The display's Energy Information showed ~20 % more heat than flow × ΔT at the same moment. Neither is a calibrated meter; for a COP you can trust, fit a heat meter and a kWh meter (three-phase on a three-phase unit).
- **COP falls with compressor speed more than with outdoor temperature.** At 3–6 °C outside: COP ~3.7 at ≤ 45 Hz, ~2.7 above 60 Hz. A fit over November hours gave COP ≈ 3.94 + 0.097·T<sub>out</sub> − 0.021·Hz (R² 0.90). Long stops followed by a 60–90 Hz catch-up cost more than running continuously at low speed. In cold weather, keeping the zone on and letting the water temperature regulate beat stop/start.

ErP fiche from the installer manual (12 kW, 55 °C application, average climate; P<sub>rated</sub> 12.2 kW, η<sub>s</sub> 155 %, T<sub>biv</sub> −7 °C):

| Condition | Heat (kW) | COP | Electrical input (kW) |
|---|---:|---:|---:|
| A−10 / W55 | 10.5 | 2.15 | 4.88 |
| A−7 / W52 | 10.8 | 2.33 | 4.64 |
| A2 / W42 | 6.8 | 3.97 | 1.71 |
| A7 / W36 | 4.3 | 5.30 | 0.81 |
| A12 / W30 | 3.2 | 8.03 | 0.40 |

Idle draw from the same fiche: 6 W off/standby, 27 W "thermostat off" (zone on, compressor off). The package uses those two values when the compressor is off.

### Water flow and the pump

- **~20 L/min (1.2 m³/h) with the pump at full speed** on the 12 kW. An Adlar technician called that normal for this unit and gave **~12 L/min as the minimum**. Adlar's manuals list nominal flow as 1.2 m³/h for the 7 kW and 1.55 m³/h for the 9 kW (both ΔT 5 K), and no figure for the 12 kW. The Aurora II manual asks for "above 10 L/min" with all zones open at commissioning.
- The flow register is in **0.1 m³/h steps**, so readings jump 18.3 → 20.0 → 21.7 L/min.
- **ΔT rises with compressor speed** at that flow: ~4.5 K at 30–39 Hz, ~6.6 K at 60–69 Hz, ~7 K at 90–97 Hz. A fit over steady hours gave ΔT ≈ 2.36 + 0.0466·Hz.
- **Pump PWM** (register `62`) is whole percent: SB-PWMout 35 % (standby), RUN-PWMout 70 % (running minimum), and 99 % = full speed with WPS enabled. The pump is a Grundfos. Flow hardly changed between 70 and 99 %, so more flow has to come from less resistance in the pipework, not a pump setting.
- The outlet pressure rises 0.3–0.4 bar when the pump starts; that is pump head, not a problem.
- The Aurora III manual lists low water flow as the first cause of **P02** (high-pressure protection). A dirt filter on the return is the first thing to clean when flow drops.

### Maximum output in frost

- The compressor's ceiling is **97 Hz**. It sat there for hours at −4 to −5.4 °C outside. Before that night, 94 Hz was the highest seen (at −2.5 °C).
- At 97 Hz it gave ~10 kW of heat (flow × ΔT, so likely a bit more), with the outlet at 35–39 °C.
- The electrical draw was ~4.2 kW at 90 Hz, measured, and the real COP in frost was ~2.1–2.4.
- At full speed a higher water setpoint adds nothing; the compressor is the limit. In frost, the room target decides whether the house holds, not how much electricity is used.
- Health in frost: discharge temperature up to ~82 °C, high pressure ~1.2 MPa, low pressure ~210 → 157 kPa as it got colder, no faults.
- No backup heater was configured. Sensors that are not fitted (TC after the aux heater, buffer TE1/TE2) read **−50 °C**.

### Defrost

- **Defrosts run on demand, not on a timer.** Right after a defrost the coil (T3) sits 2.4–3.5 K below the air (T4). Ice builds the gap to 5.8–6.8 K while the low pressure falls ~25 % (e.g. 185 → 140 kPa). Then the unit defrosts for 5.5–8 minutes.
- **The interval follows the frost rate.** About every hour at −3.5 °C, every 1.5–2.5 hours at −1 to −2 °C, every ~90 minutes of running on fog nights near 0 °C (96–99 % RH). None over 11 hours of daytime at +0.5 to +2.5 °C.
- **Signs of a fault** rather than normal frost: defrosts without that gap and pressure build-up, very short defrosts (< 3 min), defrosts in dry air or above ~5–7 °C, or a defrost every 30–40 minutes.

### Silent mode

- Silent mode is register `2103` bits 4–5 (`select.heat_pump_silent_mode`); the display can also schedule it.
- Level 2 capped the compressor at **40 Hz** and the outdoor fan at **400 rpm** (550–650 without it). Level 1's cap is still unknown.
- It improves efficiency in mild weather, but the cap is low: on the 12 kW the unit sat at its capacity limit at ~8 °C outside and fell behind on colder nights.
- A trial with level 2 and a 33 °C setpoint gave a COP of ~4.0, against ~3.5 on the unit's own 36 °C curve at 7–9 °C outside. Most of that gain came from the lower water temperature, which works without silent mode too.

### Firmware and the Modbus link

- **The firmware updates automatically** (Adlar technician). Register meanings and scaling can change without notice. If values suddenly look wrong (register 67 no longer ×10, 74/75 non-zero), suspect a firmware update before a hardware fault, and run [tools/dump_registers.py](tools/dump_registers.py).
- Brief `unavailable` blips are normal. The Homey app's developer found that the unit pauses local Modbus while it syncs with the cloud, and a longer gateway timeout helped. Users with two masters on the bus report more drops.

## Important Caveats

### Slave ID

The official protocol specifies **slave ID 251** (`0xFB`), but **slave 1** works (and is what the installer menu's Special Function Set > IP shows, and what the Homey app uses). This package uses slave 1. If you experience instability or no response, try changing `slave: 1` to `slave: 251` throughout the file.

### AC voltage and current registers do not work

Registers `3X0074` (AC input voltage) and `3X0075` (AC input current) are documented in the official Adlar Modbus protocol point list, but **return 0** on the Aurora III Pro firmware seen so far (mid-2025 to December 2026), even with the compressor at full speed. Register 76 (DC bus voltage), 77 (compressor phase current) and 79 (compressor frequency) do report.

They are kept in the package (polled every 10 minutes) so a firmware update that fills them shows up. If they work on your unit, please [open an issue](../../issues) with your firmware revision. Even then `V × A` is *apparent* power on one phase only: it ignores the power factor (0.7–0.9 on inverter drives) and, on a three-phase unit, the other two phases. Register 77 is the inverter's output to the motor, not mains current, so DC bus × 77 is not the input power either.

### Register scales: where the documentation is wrong

The Adlar Modbus manual and the official register map disagree with the unit in several places. This package follows the unit:

| Register | Documentation says | The unit actually sends |
|---|---|---|
| 12–15 (zone limits) | ×1 °C | ×1 °C (75 / 18 / 70 / 20). Version 1.0 used ×0.1 |
| 62, 63 (pump PWM) | ×0.1 % | whole % (matches the display's SB/RUN-PWMout settings) |
| 64 (flow) | ×0.1 m³/h | ×0.1 m³/h (correct; shown here in L/min) |
| 66, 67 (curve setpoints) | ×1 °C | ×0.1 °C (sends 360 for 36.0 °C) |
| 81 (4-way valve) | 1 = cooling or defrost (map) | 1 = **heating** |
| 9 ("effective mode") | live mode bits | a constant 4355, whatever the mode; probably the enabled modes |
| 101 / 102 | target mode at 101 (manual) | 101 = P81–P96 faults, target mode at **102**. Version 1.0 read 101 |
| 2109 (Auto heating setpoint) | ×1 (map) | ×0.1 °C |
| 86, 87 (pressures) | kPa | kPa **gauge** (add ~101 for absolute; only gauge fits R290's saturation curve) |

## Modbus Protocol Reference

This integration is based on the official Adlar Modbus protocol point list, and on the official Aurora III register map that the [Homey app](https://github.com/hhi/org.hhi.adlar3-heatpump-modbus) publishes (`docs/Heatpump specs/modbus/Adlar III/HHi/Adlar-III_register_map_merged.xlsx`, 125 registers). Check that map before probing an unknown register.

- **Connection**: RS-485 ModbusRTU
- **Slave address**: 251 (officially); 1 works
- **Baud rate**: 9600 bps
- **Frame format**: 8N2 (8 data bits, no parity, 2 stop bits)
- **Checksum**: CRC-16 (Modbus standard)
- **Function codes supported**: 0x03, 0x04, 0x06, 0x10
- **3X registers**: read-only (input registers, FC 0x04)
- **4X registers**: read/write (holding registers, FC 0x03/0x06/0x10); only 2100–2114 are writable

The registers used in this package:

| Register | Type | Description | Notes |
|---:|:--:|---|---|
| 1 | input | Thermostat type | 0 none; 1/2 single-zone wired contacts; 3 two zones |
| 2 | input | Zone configuration | 0 single, 1 two zones |
| 3 | input | On/off control without thermostat | SINGLE ZONE OPERATION, see [above](#why-writes-to-2107-are-ignored-and-how-to-fix-it) |
| 7 | input | Refrigerant | 0 R32, 1 R290 |
| 9 | input | Effective mode bits | constant 4355, not the live mode |
| 12–15 | input | Zone 1 heating max/min, DHW max/min | whole °C |
| 30–31 | input | Room temperature max/min | ×0.1 °C |
| 35 | input | Zone 1 emitter type | 0 FCU, 1 radiator, 2 floor; picks the curve table |
| 38 | input | System status bits | 0 oil return, 1 defrost, 2 anti-freeze, 4 disinfection, 11 ambient too low; bit 15 is always set |
| 40 | input | Room temperature (Tidr) | the sensor in the display |
| 41 | input | Leaving water after aux heater (TC) | −50 °C when not fitted |
| 42 / 43 | input | Inlet (TA) / outlet (TB) water | |
| 44 / 45 | input | Buffer tank upper/lower (TE1/TE2) | −50 °C when not fitted |
| 46 | input | DHW tank (TW) | |
| 49 / 50 / 51 | input | Coil T3 / ambient T4 / EXV outlet T5 | |
| 52 / 53 | input | Discharge (TP) / suction (TH) | |
| 56 | input | "Target outlet" TOut | tracks the measured outlet, not a target |
| 60 | input | Inlet water pressure | reserved, reads 0 |
| 61 | input | Outlet water pressure | ×0.1 bar; the real system pressure |
| 62 / 63 | input | Pump PWM output / feedback | whole % |
| 64 | input | Water flow | 0.1 m³/h steps |
| 66 / 67 | input | Zone 1 curve cooling / heating setpoint | ×0.1 °C |
| 70 / 72 | input | EEV opening (steps) / fan speed (RPM) | |
| 74 / 75 | input | AC voltage / current | read 0 |
| 76 | input | DC bus voltage | ×1 V; ~600 V idle on three-phase, ~325 V on single-phase |
| 77 | input | Compressor phase current | ×0.1 A, inverter output |
| 78 / 79 | input | Compressor target / actual frequency | Hz; 97 Hz maximum seen (12 kW) |
| 80 / 81 | input | Main pump / 4-way valve | 81: 1 = heating |
| 86 / 87 | input | High / low pressure | kPa gauge |
| 90–95 | input | Fault codes E01–E96 | one bit per code |
| 96–101 | input | Protection codes P01–P96 | one bit per code |
| 102 | input | Target operation mode | bits 3–0 zone 1, 7–4 zone 2, 11–8 DHW, 15–12 what Auto chose (0 standby, 1 cool, 2 heat, 8 DHW) |
| 103 | input | Actual operation mode | same layout |
| 2100 | holding | HVAC mode | 1 cool, 2 heat, 4 auto |
| 2101 | holding | Zone control | 0 all off, 1 zone 1, 2 zone 2, 3 all on |
| 2102 | holding | DHW on/off | |
| 2103 | holding | Function A | bit 3 forced heater, bits 4–5 silent level, bit 6 disinfection |
| 2104 | holding | Function B | reserved: **never write** |
| 2105 | holding | DHW setpoint | ×0.1 °C |
| 2106 | holding | Zone 1 cooling setpoint | ×0.1 °C; read only here |
| 2107 | holding | Zone 1 heating setpoint | ×0.1 °C; ignored while the unit follows its curve |
| 2108 / 2109 | holding | Zone 1 Auto-mode cooling / heating setpoint | ×0.1 °C; read only here |
| 2110–2113 | holding | Zone 2 setpoints | not in this package |
| 2114 | holding | Room temperature setpoint | only used with SINGLE ZONE OPERATION 2 or 3 |

## Troubleshooting

### Frequent timeouts in Home Assistant logs

- Verify Waveshare UART settings (especially **stop bits = 2**)
- Check that A and B wires are not swapped
- Make sure you used a single twisted pair for A/B (not two separate wires from different pairs)
- Consider adding a GND connection between Waveshare and the heat pump's RS485 bus reference
- Short `unavailable` blips can come from the unit itself pausing Modbus during cloud syncs (see [Firmware and the Modbus link](#firmware-and-the-modbus-link)); every template sensor in the package rides them out

### "Connection: Not connected" errors

- Verify the Waveshare is reachable: `ping <waveshare-ip>`
- Check WiFi signal strength in your router; consider an Ethernet connection or moving the AP closer
- Power-cycle the Waveshare (some firmwares hang under stress)

### Frame decode errors / corrupt data

- Indicates electrical/physical issues on the RS485 bus
- Re-terminate the wires with fresh ferrules
- Verify A/B polarity (try swapping at the Waveshare side)
- Add a 120Ω termination resistor between A and B at the bus end
- Add a GND wire if not already present

### Setpoint writes don't stick

2107 reads back what you wrote but the water temperature does not follow: the unit follows its own weather curve. Check `binary_sensor.hp_follows_own_weather_curve` and see [Why writes to 2107 are ignored](#why-writes-to-2107-are-ignored-and-how-to-fix-it).

### Values suddenly look wrong

Suspect an automatic firmware update first (see [Firmware and the Modbus link](#firmware-and-the-modbus-link)). Dump the registers and compare them with the tables above.

### Diagnostic script: dump all registers

To check which registers are populated on your unit (useful for verifying the AC voltage/current issue, or finding firmware differences), use [tools/dump_registers.py](tools/dump_registers.py). It reads every register this package uses and prints the raw value, the ×0.1 value and the expected meaning in a table you can compare against the documentation.

```bash
pip3 install pymodbus
python3 tools/dump_registers.py <WAVESHARE_IP> 8899 1
```

Arguments are optional and default to `10.57.16.59`, port `8899`, slave `1`. If you get no response, try slave `251`.

Run this while the compressor is actively running. If registers 74 and 75 return 0 while 76 and 77 return real values (e.g. 544 and 67), your unit has the same firmware limitation.

> ⚠️ While Home Assistant polls the same gateway, the two clients can receive each other's replies. pymodbus logs "request ask for transaction_id=… but got id=…", and a register can show another register's value: in one run register 96 showed register 38's 32768 (a false "P16"). Run the script twice, or compare odd values against Home Assistant's history, before believing them.

If you get different results than reported here, [please open an issue](../../issues) with your firmware revision so we can document which units do and don't expose AC voltage/current.

## Credits

- Original Modbus mapping work and HA package structure: **Onno Timmermans** ([github.com/OnnoTimmermans/HA-modbus-Adlar-aurora-Pro-III](https://github.com/OnnoTimmermans/HA-modbus-Adlar-aurora-Pro-III))
- Extended with the complete register set from the official Adlar Modbus protocol documentation
- Register map corrections from the official Aurora III register map published with the Homey app by **hhi** ([github.com/hhi/org.hhi.adlar3-heatpump-modbus](https://github.com/hhi/org.hhi.adlar3-heatpump-modbus)) and its [community forum thread](https://community.homey.app/t/adlar-warmtepomp-modbus-aansturing/154741)
- Bug fixes for current Home Assistant Modbus syntax (number platform, template select, bitwise_and as function)

## Contributing

Found an issue or have a register that's not yet mapped? PRs welcome! Especially valuable:

- Measurements from the **7 and 9 kW** models: power per Hz against a real meter, normal flow, maximum compressor frequency
- Silent mode **level 1**: which compressor frequency it caps at
- Which registers hold the display's **Energy Information** (power, heat, COP); probably among the reserved input registers 104–125
- A hardware confirmation that **2106** is the zone 1 cooling setpoint (change it on the display in Cooling mode and watch the register)
- Units where registers **74/75** report, with the firmware revision
- What bits 8 and 12 of register 9 (constant 4355) mean

## License

MIT — see `LICENSE` file.

## Disclaimer

This integration is provided as-is. The author is not affiliated with Adlar Castra B.V. or any of its subsidiaries. Modifying the Modbus communication on your heat pump:

- May void or affect your manufacturer warranty
- Should ideally be done with the knowledge of Adlar support
- Requires basic understanding of RS485 wiring and Home Assistant configuration
- Carries small but real risk of disrupting heat pump operation if done incorrectly

Always make modifications with the heat pump powered off, and have a documented way to revert your changes.
