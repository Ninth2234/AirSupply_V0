from QEnc_Pio_4 import QEnc_Pio_4 as QuadratureEncoder
from ST7567 import ST7567 as LcdScreen
from neopixel import NeoPixel
from machine import SPI,PWM
from time import ticks_ms
import config.pins as pin

if __name__ == "__main__":

    knob = QuadratureEncoder([pin.ENC_A,pin.ENC_B])
    
    spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
    lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
    
    neopixel = NeoPixel(pin.LCD_D5,3)
    neopixel[0] = (255,255,255) # type: ignore
    neopixel.write()

    buzzer = PWM(pin.BUZZER,freq=4000)

    defaultColor = (255,255,255)   
    thresholdValue = 0
    knobValueOld=0
    displayValue=0
    tOld=ticks_ms()

    time_ms0 = ticks_ms()
    while True:
        knobValue = -knob.read()
        diffKnob = knobValue-knobValueOld
        knobBtnValue = pin.ENC_BTN.value()
        rstBtnValue =  pin.LCD_RESET_BTN.value()
        
        if knobBtnValue==0:
            neopixel[0] = (255,0,0) # type: ignore
            thresholdValue = thresholdValue+diffKnob
            
        else:
            neopixel[0] = defaultColor         # type: ignore
            displayValue = displayValue+diffKnob

        neopixel[1] = (255,255,255)
        neopixel.write()
        
        if displayValue>=thresholdValue:
            defaultColor = (255,255,255)
            buzzer.duty_u16(0)
        else:
            defaultColor = (0,255,0)
            buzzer.duty_u16(32000)
            

                
        lcd.fill(0)
        lcd.text("Encoder:",0,0,1)
        lcd.text("BTN1   :",0,10,1)
        lcd.text("BTN2   :",0,20,1)
        lcd.text("LIMIT  :",0,30,1)
        
        ticks = ticks_ms()
        frameRate = round(1000/(ticks-tOld),1)
        lcd.text(str(displayValue),100-(len(str(displayValue))-1)*8,0,1)
        lcd.text(str(knobBtnValue),100-(len(str(knobBtnValue))-1)*8,10,1)
        lcd.text(str(rstBtnValue),100-(len(str(rstBtnValue))-1)*8,20,1)
        lcd.text(str(thresholdValue),100-(len(str(thresholdValue))-1)*8,30,1)
        lcd.text(str(frameRate),100-(len(str(frameRate))-1)*8,40,1)
        lcd.show()
        knobValueOld = knobValue
        tOld = ticks

        

        


