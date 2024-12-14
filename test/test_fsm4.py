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

GREEN = (255,0,0)
RED = (0,255,0)
WHITE = (255,255,255)
BLUE = (0,0,255)

MODE_SIM = 0
MODE_PUL = 1
MODE_SEL = 2

ENC_MAI = 0
ENC_ADJ = 1

VAL_PRE = 0
VAL_MAX = 1
VAL_FRE = 2



def writeScreen(lcd:LcdScreen,neopixel,mode,value,rgb):
    neopixel[0] = rgb
    neopixel.write()

    lcd.fill(0)
    lcd.text(mode,1,1)
    lcd.text("Pressure ",1,15)
    lcd.text(str(value),80,15)
    lcd.show()

class MyState(State):
    def __init__(self,name,mode,encoderMode,showValue,output):
        super().__init__(name)
        self.mode = mode
        self.encoderMode = encoderMode
        self.showValue = showValue
        self.output = output
        


# Start State
mode_selection = MyState("Mode Selection",MODE_SEL,0,0,0)

# Simple Mode States
simple_rest_ref_pressure_white = MyState("Simple Mode (Resting): Ref Pressure, Pressure Off, Light: White"  ,MODE_SIM,ENC_MAI,VAL_PRE,0)
simple_rest_ref_pressure_green = MyState("Simple Mode (Resting): Ref Pressure, Pressure On, Light: Green"   ,MODE_SIM,ENC_MAI,VAL_PRE,1)
simple_adj_ref_pressure_white  = MyState("Simple Mode (Adjusting): Ref Pressure, Pressure Off, Light: White",MODE_SIM,ENC_ADJ,VAL_PRE,0)
simple_adj_ref_pressure_green  = MyState("Simple Mode (Adjusting): Ref Pressure, Pressure On, Light: Green" ,MODE_SIM,ENC_ADJ,VAL_PRE,1)

simple_rest_max_pressure_white = MyState("Simple Mode (Resting): Max Pressure, Pressure Off, Light: White"  ,MODE_SIM,ENC_MAI,VAL_MAX,0)
simple_rest_max_pressure_green = MyState("Simple Mode (Resting): Max Pressure, Pressure On, Light: Green"   ,MODE_SIM,ENC_MAI,VAL_MAX,1)
simple_adj_max_pressure_white  = MyState("Simple Mode (Adjusting): Max Pressure, Pressure Off, Light: White",MODE_SIM,ENC_ADJ,VAL_MAX,0)
simple_adj_max_pressure_green  = MyState("Simple Mode (Adjusting): Max Pressure, Pressure On, Light: Green" ,MODE_SIM,ENC_ADJ,VAL_MAX,1)

# Pulse Mode States
pulse_rest_ref_pressure_white  = State("Pulse Mode (Resting): Ref Pressure, Pulse Off, Light: White")
pulse_rest_ref_pressure_green  = State("Pulse Mode (Resting): Ref Pressure, Pulse On, Light: Green")
pulse_adj_ref_pressure_white   = State("Pulse Mode (Adjusting): Ref Pressure, Pulse Off, Light: White")
pulse_adj_ref_pressure_green   = State("Pulse Mode (Adjusting): Ref Pressure, Pulse On, Light: Green")

pulse_rest_max_pressure_white  = State("Pulse Mode (Resting): Max Pressure, Pulse Off, Light: White")
pulse_rest_max_pressure_green  = State("Pulse Mode (Resting): Max Pressure, Pulse On, Light: Green")
pulse_adj_max_pressure_white = State("Pulse Mode (Adjusting): Max Pressure, Pulse Off, Light: White")
pulse_adj_max_pressure_green = State("Pulse Mode (Adjusting): Max Pressure, Pulse On, Light: Green")

pulse_rest_frequency_white = State("Pulse Mode (Resting): Frequency, Pulse Off, Light: White")
pulse_rest_frequency_green = State("Pulse Mode (Resting): Frequency, Pulse On, Light: Green")
pulse_adj_frequency_white = State("Pulse Mode (Adjusting): Frequency, Pulse Off, Light: White")
pulse_adj_frequency_green = State("Pulse Mode (Adjusting): Frequency, Pulse On, Light: Green")

# Total: 21 States
all_states = [
    mode_selection,
    simple_rest_ref_pressure_white,
    simple_rest_ref_pressure_green,
    simple_adj_ref_pressure_white,
    simple_adj_ref_pressure_green,
    simple_rest_max_pressure_white,
    simple_rest_max_pressure_green,
    simple_adj_max_pressure_white,
    simple_adj_max_pressure_green,
    pulse_rest_ref_pressure_white,
    pulse_rest_ref_pressure_green,
    pulse_adj_ref_pressure_white,
    pulse_adj_ref_pressure_green,
    pulse_rest_max_pressure_white,
    pulse_rest_max_pressure_green,
    pulse_adj_max_pressure_white,
    pulse_adj_max_pressure_green,
    pulse_rest_frequency_white,
    pulse_rest_frequency_green,
    pulse_adj_frequency_white,
    pulse_adj_frequency_green,
]

START_STATE = mode_selection



class AirSupply(StateMachine):
    
#     def startup(self):
    
#         self.add_state(S_sron)
#         self.add_state(S_srof,initial=True)
#         self.add_state(S_saon)
#         self.add_state(S_saof)
        
#         self.add_transition(S_sron, S_srof, events=['single_pressed'])
#         self.add_transition(S_srof, S_sron, events=['single_pressed'])
#         self.add_transition(S_saof, S_saon, events=['single_pressed'])
#         self.add_transition(S_saon, S_saof, events=['single_pressed'])
    def __init__(self,name):
        super().__init__(name)
        self.PRESS             = Event("Press")
        self.PRESS_N_HOLD      = Event("Press and Hold")
        self.DOUBLE_PRESS      = Event("Double Press")
        self.ENCODER_CHANGE    = Event("Encoder Change")
        self.ENCODER_MAINTAIN  = Event("Encoder Maintain")

        for state in all_states:
            if state == START_STATE:
                self.add_state(state, initial=True)
            else:
                self.add_state(state)

        self._selectedMode = 0

        # Adding transitions for each state
        self.add_transition(mode_selection, simple_rest_ref_pressure_white, events=["Press"], condition=lambda state,event:self._selectedMode==0)
        # self.add_transition(mode_selection, pulse_rest_ref_pressure_white, events=["Press and Hold"])

        # Transitions for Simple Mode (Resting)
        self.add_transition(simple_rest_ref_pressure_white, simple_rest_ref_pressure_green, events=["Press"])
        self.add_transition(simple_rest_ref_pressure_green, simple_rest_ref_pressure_white, events=["Press"])
        self.add_transition(simple_rest_ref_pressure_white, simple_adj_ref_pressure_white, events=["Encoder Change"])
        self.add_transition(simple_rest_ref_pressure_green, simple_adj_ref_pressure_green, events=["Encoder Change"])
        self.add_transition(simple_adj_ref_pressure_white, simple_rest_ref_pressure_white, events=["Encoder Maintain"])
        self.add_transition(simple_adj_ref_pressure_green, simple_rest_ref_pressure_green, events=["Encoder Maintain"])
        self.add_transition(simple_adj_ref_pressure_green, simple_rest_ref_pressure_green, events=["Press"])
        self.add_transition(simple_adj_ref_pressure_white, simple_rest_ref_pressure_white, events=["Press"])

        # # Transitions for Simple Mode (Adjusting)
        # self.add_transition(simple_adj_ref_pressure_white, simple_adj_ref_pressure_green, events=["Encoder Change"])
        # self.add_transition(simple_adj_ref_pressure_green, simple_adj_ref_pressure_white, events=["Encoder Maintain"])
        
        
        # self.add_transition(simple_adj_ref_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Simple Mode (Max Pressure)
        # self.add_transition(simple_rest_max_pressure_white, simple_rest_max_pressure_green, events=["Encoder Change"])
        # self.add_transition(simple_rest_max_pressure_green, simple_rest_max_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(simple_rest_max_pressure_white, simple_adj_max_pressure_white, events=["Press"])
        # self.add_transition(simple_rest_max_pressure_green, simple_adj_max_pressure_green, events=["Press"])
        # self.add_transition(simple_rest_max_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Simple Mode (Adjusting Max Pressure)
        # self.add_transition(simple_adj_max_pressure_white, simple_adj_max_pressure_green, events=["Encoder Change"])
        # self.add_transition(simple_adj_max_pressure_green, simple_adj_max_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(simple_adj_max_pressure_white, simple_rest_max_pressure_white, events=["Press"])
        # self.add_transition(simple_adj_max_pressure_green, simple_rest_max_pressure_green, events=["Press"])
        # self.add_transition(simple_adj_max_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Pulse Mode (Resting)
        # self.add_transition(pulse_rest_ref_pressure_white, pulse_rest_ref_pressure_green, events=["Encoder Change"])
        # self.add_transition(pulse_rest_ref_pressure_green, pulse_rest_ref_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_rest_ref_pressure_white, pulse_adj_ref_pressure_white, events=["Press"])
        # self.add_transition(pulse_rest_ref_pressure_green, pulse_adj_ref_pressure_green, events=["Press"])
        # self.add_transition(pulse_rest_ref_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Pulse Mode (Adjusting)
        # self.add_transition(pulse_adj_ref_pressure_white, pulse_adj_ref_pressure_green, events=["Encoder Change"])
        # self.add_transition(pulse_adj_ref_pressure_green, pulse_adj_ref_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_adj_ref_pressure_white, pulse_rest_ref_pressure_white, events=["Press"])
        # self.add_transition(pulse_adj_ref_pressure_green, pulse_rest_ref_pressure_green, events=["Press"])
        # self.add_transition(pulse_adj_ref_pressure_white, mode_selection, events=["Press and Hold"])

        # # Additional transitions for Pulse Mode (Max Pressure and Frequency)
        # self.add_transition(pulse_rest_max_pressure_white, pulse_rest_max_pressure_green, events=["Encoder Change"])
        # self.add_transition(pulse_rest_max_pressure_green, pulse_rest_max_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_rest_max_pressure_white, pulse_adj_max_pressure_white, events=["Press"])
        # self.add_transition(pulse_rest_max_pressure_green, pulse_adj_max_pressure_green, events=["Press"])
        # self.add_transition(pulse_rest_max_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Pulse Mode (Adjusting Max Pressure)
        # self.add_transition(pulse_adj_max_pressure_white, pulse_adj_max_pressure_green, events=["Encoder Change"])
        # self.add_transition(pulse_adj_max_pressure_green, pulse_adj_max_pressure_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_adj_max_pressure_white, pulse_rest_max_pressure_white, events=["Press"])
        # self.add_transition(pulse_adj_max_pressure_green, pulse_rest_max_pressure_green, events=["Press"])
        # self.add_transition(pulse_adj_max_pressure_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Pulse Mode (Frequency)
        # self.add_transition(pulse_rest_frequency_white, pulse_rest_frequency_green, events=["Encoder Change"])
        # self.add_transition(pulse_rest_frequency_green, pulse_rest_frequency_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_rest_frequency_white, pulse_adj_frequency_white, events=["Press"])
        # self.add_transition(pulse_rest_frequency_green, pulse_adj_frequency_green, events=["Press"])
        # self.add_transition(pulse_rest_frequency_white, mode_selection, events=["Press and Hold"])

        # # Transitions for Pulse Mode (Adjusting Frequency)
        # self.add_transition(pulse_adj_frequency_white, pulse_adj_frequency_green, events=["Encoder Change"])
        # self.add_transition(pulse_adj_frequency_green, pulse_adj_frequency_white, events=["Encoder Maintain"])
        # self.add_transition(pulse_adj_frequency_white, pulse_rest_frequency_white, events=["Press"])
        # self.add_transition(pulse_adj_frequency_green, pulse_rest_frequency_green, events=["Press"])
        # self.add_transition(pulse_adj_frequency_white, mode_selection, events=["Press and Hold"])

        for state in all_states:
            if not state == mode_selection:
                self.add_transition(state, mode_selection, events=["Press and Hold"])
                
        
            


    def pressCallback(self):
        self._eventCallback(self.PRESS)

    def pressAndHoldCallback(self):
        self._eventCallback(self.PRESS_N_HOLD)

    def doublePressCallback(self):
        self._eventCallback(self.DOUBLE_PRESS)

    def encoderChangeCallback(self,knob:Knob):
        if self.state == mode_selection:
            if knob.dir < 0:
                self._selectedMode = 0                
            elif knob.dir > 0:
                self._selectedMode = 1
        self._eventCallback(self.ENCODER_CHANGE)

    def encoderMaintainCallback(self,knob:Knob):
        self._eventCallback(self.ENCODER_MAINTAIN)

    def _eventCallback(self,event):
        print(event)
        self.dispatch(event)

    

    


class AirSupplyScreen():
    def __init__(self,lcd:LcdScreen,neopixel:NeoPixel,neopixel_channel=0):
        self.lcd = lcd
        self.neopixel = neopixel
        self.neopixel_channel = neopixel_channel

        self.COL_VAR = 5
        self.COL_UNIT = 105
        self.SPACE_UNIT = 2
        self.ROW_WIDTH = 10

        

    def _text_variable(self,row_px,var_name:str,str_value:str,unit_name:str,color=1):
        size_value = len(str_value)
        
        self.lcd.text(var_name,self.COL_VAR,row_px,color)
        self.lcd.text(str_value,self.COL_UNIT-self.SPACE_UNIT-size_value*8,row_px,color)
        self.lcd.text(unit_name,self.COL_UNIT,row_px,color)

    def _modeSelction(self,mode):
        self.lcd.fill(0)
        self.lcd.text("Mode Selection",0,0)
        if mode == 0:
            self.lcd.rect(0,1*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
            self.lcd.text("Simple Mode",self.COL_VAR,1*self.ROW_WIDTH,0)
            self.lcd.text("Pulse Mode",self.COL_VAR,2*self.ROW_WIDTH,1)
        elif mode == 1:
            self.lcd.rect(0,2*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
            self.lcd.text("Simple Mode",self.COL_VAR,1*self.ROW_WIDTH,1)
            self.lcd.text("Pulse Mode",self.COL_VAR,2*self.ROW_WIDTH,0)
            

        self._writeScreen()

    def _restScreenSimpleMode(self,pressure,pressureState):
        self.lcd.fill(0)
        self.lcd.text("Simple Mode",0,0)

        self._text_variable(1*self.ROW_WIDTH,"Pressure",str(pressure),"kPa")

        if pressureState ==1:
            self._writeScreen(GREEN)
        else:
            self._writeScreen(WHITE)

    def _adjustingScreenSimpleMode(self,pressure,pressureState):
        self.lcd.fill(0)
        self.lcd.text("Simple Mode",0,0)

        self.lcd.rect(0,1*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
        self._text_variable(1*self.ROW_WIDTH,"Pressure",str(pressure),"kPa",0)
        self._text_variable(2*self.ROW_WIDTH,"Max Pres",str(pressure),"kPa")

        if pressureState ==1:
            self._writeScreen(GREEN)
        else:
            self._writeScreen(WHITE)

    def _writeScreen(self,color=None):
        if color is None:
            self.neopixel[self.neopixel_channel] = (255,255,255) # type: ignore
        else:
            self.neopixel[self.neopixel_channel] = color # type: ignore
        self.neopixel.write()
        self.lcd.show()

    def show(self,sm:AirSupply):

        if sm.state.mode == MODE_SEL:
            self._modeSelction(sm._selectedMode)

        if sm.state.mode == MODE_SIM:
            if sm.state.encoderMode == ENC_ADJ:
                self._adjustingScreenSimpleMode(100,sm.state.output)
            if sm.state.encoderMode == ENC_MAI:
                self._restScreenSimpleMode(100,sm.state.output)

        
        











if __name__ == "__main__":

    spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
    lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
    np = NeoPixel(pin.LCD_D5,3)

    knob = Knob(QEnc_Pio_4((pin.ENC_A,pin.ENC_B)),isReversed=True)
    button = Button(pin.ENC_BTN)

    airSupply = AirSupply("Airsupply")
    asScreen = AirSupplyScreen(lcd,np)
    # Add all states, marking 'mode_selection' as the initial state
    

    button.pressed_callback=airSupply.pressCallback
    button.double_pressed_callback=airSupply.doublePressCallback
    button.pressed_and_hold_callback=airSupply.pressAndHoldCallback
    knob.is_changing=airSupply.encoderChangeCallback
    knob.stop_changing=airSupply.encoderMaintainCallback

    airSupply.initialize()    

    print(airSupply.state)

    while True:

        asScreen.show(airSupply)
        print(airSupply.state, airSupply.state.mode)

        
        time.sleep(0.5)