#!/usr/bin/env python3
"""
Dump the Adlar Aurora III Pro Modbus registers this package uses via the
Waveshare TCP-to-RTU gateway, and print the raw and ÷10 (scaled) values next
to what a working unit shows (see the README's register tables).

Useful for:
  - Verifying which registers are populated on your firmware revision
    (e.g. checking whether registers 74/75 — AC voltage/current — return
    zero on your unit; see README "Important Caveats").
  - Comparing values between the Adlar documentation and the live unit.
  - Discovering scale-factor inconsistencies before wiring a sensor.
  - Checking after an automatic firmware update whether register meanings
    or scaling changed.

Usage:
  pip3 install pymodbus
  python3 dump_registers.py [HOST] [PORT] [SLAVE]

  HOST   Waveshare gateway IP (default: 10.57.16.59)
  PORT   TCP port (default: 8899)
  SLAVE  Modbus slave ID (default: 1; try 251 if no response)

Run while the compressor is actively running for the most informative output.
"""

import sys
from pymodbus.client import ModbusTcpClient

REGISTERS = [
    # (address, type, name, what a working unit shows; see README tables)
    (1,    '3X', 'Thermostat type',          '0 none, 1/2 single zone, 3 two zones'),
    (2,    '3X', 'Zone config',              '0 single, 1 two zones'),
    (3,    '3X', 'On/off control (SZO)',     '0/2 follow 2107, 1/3 own curve'),
    (7,    '3X', 'Refrigerant',              '1 = R290'),
    (9,    '3X', 'Effective mode bits',      'constant 4355'),
    (12,   '3X', 'Z1 heating max',           'whole C (75)'),
    (13,   '3X', 'Z1 heating min',           'whole C (18)'),
    (35,   '3X', 'Z1 emitter type',          '0 FCU, 1 radiator, 2 floor'),
    (38,   '3X', 'System status bits',       'bit1 defrost; bit15 always set'),
    (40,   '3X', 'Room temp Tidr',           'x0.1 C, display sensor'),
    (41,   '3X', 'After aux heater TC',      '-500 (-50 C) if not fitted'),
    (42,   '3X', 'Inlet water TA',           'x0.1 C'),
    (43,   '3X', 'Outlet water TB',          'x0.1 C'),
    (44,   '3X', 'Buffer upper TE1',         '-500 (-50 C) if not fitted'),
    (46,   '3X', 'DHW tank TW',              'x0.1 C'),
    (49,   '3X', 'Outdoor coil T3',          'x0.1 C'),
    (50,   '3X', 'Ambient T4',               'x0.1 C'),
    (51,   '3X', 'EXV outlet T5',            'x0.1 C'),
    (52,   '3X', 'Discharge TP',             'x0.1 C'),
    (53,   '3X', 'Suction TH',               'x0.1 C'),
    (56,   '3X', 'TOut',                     'x0.1 C, tracks outlet TB'),
    (60,   '3X', 'Inlet water pressure',     'reserved, 0'),
    (61,   '3X', 'Outlet water pressure',    'x0.1 bar'),
    (62,   '3X', 'Pump PWM output',          'whole %: 35 idle, 70-99 run'),
    (63,   '3X', 'Pump PWM feedback',        'whole %'),
    (64,   '3X', 'Water flow',               'x0.1 m3/h (12 = 20 L/min)'),
    (66,   '3X', 'Z1 curve cooling set',     'x0.1 C (manual: x1)'),
    (67,   '3X', 'Z1 curve heating set',     'x0.1 C (manual: x1)'),
    (70,   '3X', 'EEV main opening',         'steps'),
    (72,   '3X', 'No.1 DC fan speed',        'rpm'),
    (74,   '3X', 'AC input voltage',         '0 on firmware seen so far'),
    (75,   '3X', 'AC input current',         '0 on firmware seen so far'),
    (76,   '3X', 'DC bus voltage',           'V: ~600 3-phase, ~325 1-phase'),
    (77,   '3X', 'Compressor phase current', 'x0.1 A, inverter output'),
    (78,   '3X', 'Compressor target freq',   'Hz'),
    (79,   '3X', 'Compressor actual freq',   'Hz, max 97 seen (12 kW)'),
    (80,   '3X', 'Main water pump',          '0 off, 1 on'),
    (81,   '3X', 'Four-way valve',           '1 = heating'),
    (86,   '3X', 'High pressure',            'kPa gauge'),
    (87,   '3X', 'Low pressure',             'kPa gauge'),
    (90,   '3X', 'Errors E01-E16',           'bitfield, 0 = none'),
    (91,   '3X', 'Errors E17-E32',           'bitfield'),
    (92,   '3X', 'Errors E33-E48',           'bitfield'),
    (93,   '3X', 'Errors E49-E64',           'bitfield'),
    (94,   '3X', 'Errors E65-E80',           'bitfield'),
    (95,   '3X', 'Errors E81-E96',           'bitfield'),
    (96,   '3X', 'Protection P01-P16',       'bitfield'),
    (97,   '3X', 'Protection P17-P32',       'bitfield'),
    (98,   '3X', 'Protection P33-P48',       'bitfield'),
    (99,   '3X', 'Protection P49-P64',       'bitfield'),
    (100,  '3X', 'Protection P65-P80',       'bitfield'),
    (101,  '3X', 'Protection P81-P96',       'bitfield (not the mode)'),
    (102,  '3X', 'Target operation mode',    '0x2022 heating'),
    (103,  '3X', 'Actual operation mode',    'low nibble 2 = heating'),
    (2100, '4X', 'HVAC mode',                '1 cool, 2 heat, 4 auto'),
    (2101, '4X', 'Zone control',             '0 off, 1 Z1, 2 Z2, 3 all'),
    (2102, '4X', 'DHW on/off',               '0/1'),
    (2103, '4X', 'Function A bits',          'b3 heater, b4-5 silent, b6 disinf.'),
    (2104, '4X', 'Function B (reserved)',    'never write'),
    (2105, '4X', 'DHW setpoint',             'x0.1 C'),
    (2106, '4X', 'Z1 cooling setpoint',      'x0.1 C'),
    (2107, '4X', 'Z1 heating setpoint',      'x0.1 C'),
    (2108, '4X', 'Z1 Auto cooling setpoint', 'x0.1 C'),
    (2109, '4X', 'Z1 Auto heating setpoint', 'x0.1 C (map: x1)'),
    (2114, '4X', 'Room temp setpoint',       'x0.1 C'),
]

# Temperatures are signed (int16): -50.0 C arrives as 65036. The rest are
# unsigned, and bitfields such as 38 have bit 15 set.
SIGNED = set(range(40, 57)) | {66, 67} | set(range(2105, 2115))


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else '10.57.16.59'
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8899
    slave = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    c = ModbusTcpClient(host, port=port, timeout=5)
    c.connect()

    print(f"Host {host}:{port}  slave {slave}")
    print(f"{'Addr':>6} {'Type':<4} {'Name':<26} {'Raw':>8} {'÷10':>8}  Expected")
    print("-" * 100)

    for addr, reg_type, name, expected in REGISTERS:
        try:
            if reg_type == '3X':
                try:
                    r = c.read_input_registers(address=addr, count=1, device_id=slave)
                except TypeError:
                    r = c.read_input_registers(address=addr, count=1, slave=slave)
            else:
                try:
                    r = c.read_holding_registers(address=addr, count=1, device_id=slave)
                except TypeError:
                    r = c.read_holding_registers(address=addr, count=1, slave=slave)

            if r.isError():
                print(f"{addr:>6} {reg_type:<4} {name:<26} {'ERROR':>8}")
            else:
                val = r.registers[0]
                if addr in SIGNED and val >= 0x8000:  # below-zero temperatures
                    val -= 0x10000
                print(f"{addr:>6} {reg_type:<4} {name:<26} {val:>8} {val/10:>8.1f}  {expected}")
        except Exception as e:
            print(f"{addr:>6} {reg_type:<4} {name:<26} EXC: {e}")

    c.close()


if __name__ == '__main__':
    main()
