import machine
import time
from pysm import State, StateMachine, Event
from Button import Button
import config.pins as pin
from ST7567 import ST7567 as LcdScreen
from machine import SPI
from neopixel import NeoPixel
from knob import Knob
from QEnc_Pio_4 import QEnc_Pio_4

def writeScreen(lcd:LcdScreen,neopixel,mode,value,rgb):
    neopixel[0] = rgb
    neopixel.write()

    lcd.fill(0)
    lcd.text(mode,1,1)
    lcd.text("Pressure ",1,15)
    lcd.text(str(value),80,15)
    lcd.show()


def open_valve(state, event):
    
    print("Valve is opened")

def close_valve(state, event):
    print("Valve is closed")

spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
np = NeoPixel(pin.LCD_D5,3)


pOn = State('pOn')
pOff = State('pOff')

sm = StateMachine('sm')
sm.add_state(pOn)
sm.add_state(pOff, initial=True)

sm.add_transition(pOn, pOff, events=['single_pressed'])
sm.add_transition(pOff, pOn, events=['single_pressed'])

pOn.handlers = {'enter': open_valve, 'exit': close_valve}

button = Button(pin.ENC_BTN)
button.pressed_callback=lambda : sm.dispatch(Event("single_pressed"))

sm.initialize()
knob = Knob(QEnc_Pio_4((pin.ENC_A,pin.ENC_B)),isReversed=True)
    
while True:

    if sm.state == pOn:
        writeScreen(lcd,np,"Simple Mode",knob.value(),(255,0,0))
    else:
        writeScreen(lcd,np,"Simple Mode",knob.value(),(255,255,255))
    time.sleep(0.2)