from DfrobotGP8403 import DfrobotGP8403
from machine import Pin
# DAC_SDA_Pin = Pin(8,Pin.OUT)
# DAC_SCL_Pin = Pin(9,Pin.OUT)

dac = DfrobotGP8403(0x58,5,4,1_000_000)

dac.set_dac_out_voltage(0,0)