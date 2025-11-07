# ⚙️ Supported Commands in serial interface

| Command | Description | Example | Response |
|----------|--------------|----------|-----------|
| `vers` | Report firmware version | `vers` | `vers:Air Supply V1.1` |
| `home` | Return to home state (reset parameters and mode) | `home` | `ok` |
| `mode` | Read current operation mode | `mode` | `mode = simple` |
| `mode=<simple/pulse>` | Set operation mode | `mode pulse` | `ok` |
| `pref` | Read reference pressure (kPa) | `pref` | `pref = 120` |
| `pref=<value>` | Set reference pressure (kPa) | `-` | `ok` |
| `pmax` | Read maximum pressure (kPa) | `pmax` | `pmax = 200` |
| `pmax=<value>` | Set maximum pressure (kPa) | `-` | `ok` |
| `freq` | Read pulse frequency (Hz) | `freq` | `freq = 1.0` |
| `freq=<value>` | Set pulse frequency (Hz) | `-` | `ok` |
| `valve=<on/off>` | Manually open or close the valve output | `-` | `ok` |
| `pres` | Read current measured pressure | `pres` | `pres = 123` |
