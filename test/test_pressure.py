import DfrobotGP8403
from config import pins
from machine import ADC
from time import sleep


dac = DfrobotGP8403.DfrobotGP8403(0x58,pins.DAC_SCL_Pin,pins.DAC_SDA_Pin,1_000_000)

# dac.set_dac_out_voltage(5000,0)


dac.set_dac_out_range(DfrobotGP8403.OUTPUT_RANGE_5V)
dac.set_dac_out_voltage(3000,0)

def readPressure(val):
    ret = val/65535*3.3 ## volt
    # ret = (ret-1)/4*900
    return ret





while True:
    pressureSensor = ADC(pins.PRESSURE_ADC_Pin)
    val = pressureSensor.read_u16()
    print(readPressure(val))
    sleep(0.1)
