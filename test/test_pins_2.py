if __name__ == "__main__":

    from time import sleep
    from machine import ADC,I2C
    from config import pins
    import DfrobotGP8403



    


    # i2c = I2C(1,sda=DAC_SDA_Pin,scl=DAC_SCL_Pin)
    
    dac = DfrobotGP8403.DfrobotGP8403(0x58, pins.DAC_SCL_Pin, pins.DAC_SDA_Pin,400_000)
    dac.set_dac_out_range(DfrobotGP8403.OUTPUT_RANGE_10V) # 5V=5000mV, 10V=10000mV
    dac.set_dac_out_voltage(0, 0) # mV

    pressure = ADC(pins.PRESSURE_ADC_Pin)

    pins.SOLENOID_Pin.on()
    while True:
        print(pressure.read_u16())
        sleep(0.5)

