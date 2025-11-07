from machine import Pin

ENC_BTN             = Pin(8,Pin.IN)
ENC_A               = Pin(10,Pin.IN,Pin.PULL_UP)
ENC_B               = Pin(11,Pin.IN,Pin.PULL_UP)

BUZZER              = Pin(12,Pin.OUT)

LCD_EN              = Pin(13,Pin.OUT) ## LCD_CS
LCD_RS              = Pin(22) ## LCD_A0
LCD_D4              = Pin(20) ## LCD_RST
LCD_D5              = Pin(21) ## Neopixel
# LCD_D6          = Pin(8)
# LCD_D7          = Pin(9)

LCD_SPI_MISO        = Pin(12)
LCD_SPI_MOSI        = Pin(15,Pin.OUT)
LCD_SPI_SCK         = Pin(14,Pin.OUT)
# LCD_SPI_CS      = Pin(13,Pin.OUT)

# LCD_SPI_DET     = Pin(11)
LCD_RESET_BTN       = Pin(10,Pin.IN,Pin.PULL_UP)


DAC_SDA_Pin = Pin(4,Pin.OUT)
DAC_SCL_Pin = Pin(5,Pin.OUT)

SOLENOID_Pin = Pin(26,Pin.OUT)
PRESSURE_ADC_Pin = Pin(27)

audio_0 = Pin(3,Pin.OUT)
audio_1 = Pin(18,Pin.OUT)
audio_2 = Pin(19,Pin.OUT)

UART_TX_Pin = Pin(16)
UART_RX_Pin = Pin(17)


if __name__ == "__main__":

    # from time import sleep
    # from machine import ADC,I2C

    # import DfrobotGP8403



    LCD_D5.low()


    # i2c = I2C(1,sda=DAC_SDA_Pin,scl=DAC_SCL_Pin)
    
    # dac = DfrobotGP8403.DfrobotGP8403(0x58, DAC_SCL_Pin, DAC_SDA_Pin,400_000)
    # dac.set_dac_out_range(DfrobotGP8403.OUTPUT_RANGE_10V) # 5V=5000mV, 10V=10000mV
    # dac.set_dac_out_voltage(0, 0) # mV


    # SOLENOID_Pin.on()
    # while True:
    #     print(PRESSURE_ADC_Pin.read_u16())
    #     sleep(0.5)



