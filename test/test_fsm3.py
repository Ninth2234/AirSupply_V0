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


spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
np = NeoPixel(pin.LCD_D5,3)

knob = Knob(QEnc_Pio_4((pin.ENC_A,pin.ENC_B)),isReversed=True)
button = Button(pin.ENC_BTN)
    
S_sron = State("Restingon")
S_srof = State("Restingoff")
S_saon = State("Adjustingon")
S_saof = State("Adjustingoff")

e_singlePressed = Event("single_pressed")
e_adjusting = Event("adjusting")
e_maintaining = Event("maintaining")

class AirSupply(StateMachine):
    ...
#     def startup(self):
    
#         self.add_state(S_sron)
#         self.add_state(S_srof,initial=True)
#         self.add_state(S_saon)
#         self.add_state(S_saof)
        
#         self.add_transition(S_sron, S_srof, events=['single_pressed'])
#         self.add_transition(S_srof, S_sron, events=['single_pressed'])
#         self.add_transition(S_saof, S_saon, events=['single_pressed'])
#         self.add_transition(S_saon, S_saof, events=['single_pressed'])



airSupply = AirSupply("Airsupply")




airSupply.add_state(S_sron)
airSupply.add_state(S_srof,initial=True)
airSupply.add_state(S_saon)
airSupply.add_state(S_saof)
airSupply.add_transition(S_sron, S_srof, events=['single_pressed'])
airSupply.add_transition(S_srof, S_sron, events=['single_pressed'])
airSupply.add_transition(S_saof, S_saon, events=['single_pressed'])
airSupply.add_transition(S_saon, S_saof, events=['single_pressed'])

airSupply.add_transition(S_sron, S_saon, events=['adjusting'])
airSupply.add_transition(S_saon, S_saof, events=['maintaining'])
airSupply.add_transition(S_srof, S_saof, events=['adjusting'])
airSupply.add_transition(S_saof, S_srof, events=['maintaining'])


def callback():
    airSupply.dispatch(e_adjusting)
    print("changing")

button.pressed_callback=lambda:airSupply.dispatch(e_singlePressed)
knob.is_changing=callback
knob.stop_changing=lambda:airSupply.dispatch(e_maintaining)

airSupply.initialize()
while True:

    if airSupply.state == S_sron:
        writeScreen(lcd,np,"Simple Mode",knob.value(),(255,0,0))
    else:
        writeScreen(lcd,np,"Simple Mode",knob.value(),(255,255,255))
    time.sleep(0.2)
    print(airSupply.state)