# adc

12-bit Multi-Channel SAR ADC with Analog Watchdog IP (`RegIf` APB4 slave).

## Features

- Parameterized external analog channels (`channels: 2..8`) plus optional internal calibrated temperature sensor (`tempSensor` on virtual channel 7).
- Single-shot and continuous conversion (`CR.START`/`CONT`), configurable sample period (`SMPR`), and analog watchdog lower/upper bound comparator (`AWD_LO..AWD_HI`) generating `AWD` IRQ.
