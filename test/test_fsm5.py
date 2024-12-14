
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
from machine import Timer,ADC
import DfrobotGP8403 as dacI2c

GREEN = (255,0,0)
RED = (0,255,0)
WHITE = (255,255,255)
BLUE = (0,0,255)

DEFAULT_REF_PRESSURE = 0
DEFAULT_MAX_PRESSURE = 200
MIN_TOTAL_PRESSURE   = 0
MAX_TOTAL_PRESSURE   = 1000
DEFAULT_PULSE_FREQ   = 1

KNOB_GAIN_PRESSURE   = 10

PULSE_FREQ_ADJ_GAIN  = 0.1

outputOn        = State("On")
outputOff       = State("Off")

adjusting       = State("adjusting")
maintaining     = State("maintaining")

simplePressure  = State("simple_mode_ref_pressure")
simpleMax       = State("simple_mode_max_pressure")

pulsePressure   = State("pulse_mode_ref_pressure")
pulseFreq       = State("pulse_mode_freq")
pulseMax        = State("pulse_mode_max")

selectionMode   = StateMachine("Mode:Selection")
simpleMode      = StateMachine("Mode:simple")
pulseMode       = StateMachine("Mode:pulse")

selectSimple    = State("select_simple_mode")
selectPulse     = State("select_pulse_mode")

class AirSupply(StateMachine):
    def __init__(self,name,valvePin):
        super().__init__(name)
        self.valvePin = valvePin
        ## EVENT
        self.PRESS             = Event("Press")
        self.PRESS_N_HOLD      = Event("Press and Hold")
        self.DOUBLE_PRESS      = Event("Double Press")
        self.ENCODER_CHANGE    = Event("Encoder Change")
        self.ENCODER_MAINTAIN  = Event("Encoder Maintain")
        # self.ENCODER_CHANGE_P  = Event("Encoder +")
        # self.ENCODER_CHANGE_N  = Event("Encoder +")

        ## MAIN STATE
        self.add_state(selectionMode,initial=True)
        self.add_state(simpleMode)
        self.add_state(pulseMode)

        self.add_transition(selectionMode,simpleMode,["Press"],condition=lambda a,b: self._selectedMode==simpleMode)
        self.add_transition(selectionMode,pulseMode,["Press"],condition=lambda a,b: self._selectedMode==pulseMode)
        self.add_transition(simpleMode,selectionMode,["Press and Hold"])
        self.add_transition(pulseMode,selectionMode,["Press and Hold"])

        ## SIMPLE MODE
        simpleMode.add_state(simplePressure,initial=True)
        simpleMode.add_state(simpleMax)

        simpleMode.add_transition(simplePressure,simpleMax,["Double Press"])
        simpleMode.add_transition(simpleMax,simplePressure,["Double Press"])

        ## PULSE MODE
        pulseMode.add_state(pulsePressure,initial=True)
        pulseMode.add_state(pulseFreq)
        pulseMode.add_state(pulseMax)
        
        pulseMode.add_transition(pulsePressure,pulseFreq,["Double Press"])
        pulseMode.add_transition(pulseFreq,pulseMax,["Double Press"])
        pulseMode.add_transition(pulseMax,pulsePressure,["Double Press"])

        ## VAVLE STATE MACHINE
        self.valveSM = StateMachine("Valve")
        
        self.valveSM.add_state(outputOff,initial=True)
        self.valveSM.add_state(outputOn)

        self.valveSM.add_transition(outputOff,outputOn,["Press"])
        self.valveSM.add_transition(outputOn,outputOff,["Press"])

        ## ENCODER STATE MACHINE
        self.encoderSM = StateMachine("Encoder")

        self.encoderSM.add_state(maintaining,initial=True)
        self.encoderSM.add_state(adjusting)

        self.encoderSM.add_transition(maintaining,adjusting,["Encoder Change", "Double Press"],action=self._extend_adjusting_timeout)
        self.encoderSM.add_transition(adjusting,None,["Encoder Change", "Double Press"],action=self._extend_adjusting_timeout)
        self.encoderSM.add_transition(adjusting,maintaining,["Encoder Maintain"])

        self._timer = Timer()
        self._pulse_timer = Timer()
        self._selectedMode = simpleMode
        self._encoderValue = 0
        self.feedback_pressure = 0.0 ## FLOAT


        self.alpha = 0.1
        
        self.ref_pressure = DEFAULT_REF_PRESSURE
        self.max_pressure = DEFAULT_MAX_PRESSURE
        self.pulse_freq   = DEFAULT_PULSE_FREQ
        
        selectionMode.handlers = {'enter':self._reset}
        simpleMode.handlers = {'enter':self._on_enter}
        pulseMode.handlers = {'enter':self._on_enter}

        outputOn.handlers = {'enter':self._valve_on_handler}
        outputOff.handlers = {'enter':self._valve_off_handler}

        self.valveSM.initialize()
        self.encoderSM.initialize()

    def _reset(self,*args):
        self.ref_pressure = DEFAULT_REF_PRESSURE
        self.max_pressure = DEFAULT_MAX_PRESSURE
        self.pulse_freq   = DEFAULT_PULSE_FREQ
        
        self._pulse_timer.deinit()
        self.valvePin.off()
        

    def _extend_adjusting_timeout(self,*args):
        self._timer.init(mode=Timer.ONE_SHOT,period=1000,callback=self.encoderMaintainCallback)
       
    def _on_enter(self,state,event):        
        self.valveSM.initialize()
        self.encoderSM.initialize()        

    def pressCallback(self):
        self._eventCallback(self.PRESS)

    def pressAndHoldCallback(self):
        self._eventCallback(self.PRESS_N_HOLD)

    def doublePressCallback(self):
        knob._lastTick = time.ticks_ms()
        self._eventCallback(self.DOUBLE_PRESS)

    def encoderChangeCallback(self,knob:Knob):
        self._eventCallback(self.ENCODER_CHANGE)

    def encoderMaintainCallback(self,knob:Knob):
        self._eventCallback(self.ENCODER_MAINTAIN)

    def _eventCallback(self,event):
        if not self.state == selectionMode:
            self.encoderSM.dispatch(event)
            self.valveSM.dispatch(event)
        print(event)
        self.dispatch(event)

    def _updateEncoder(self,value):
        diffValue = value-self._encoderValue

        if diffValue != 0:
            self._eventCallback(self.ENCODER_CHANGE)

        if self.state == selectionMode:
            if diffValue > 0:
                self._selectedMode = pulseMode
            elif diffValue <0:
                self._selectedMode = simpleMode

        if self.state.state in [simplePressure,pulsePressure]:
            _ref_p = self.ref_pressure + diffValue*KNOB_GAIN_PRESSURE

            if _ref_p > self.max_pressure:
                _ref_p = self.max_pressure
            elif _ref_p < MIN_TOTAL_PRESSURE:
                _ref_p = MIN_TOTAL_PRESSURE
            self.ref_pressure = _ref_p

        elif self.state.state in [simpleMax,pulseMax]:
            _max_p = self.max_pressure + diffValue

            if _max_p > MAX_TOTAL_PRESSURE:
                _max_p = MAX_TOTAL_PRESSURE
            elif _max_p < MIN_TOTAL_PRESSURE:
                _max_p = MIN_TOTAL_PRESSURE
                 
            self.max_pressure = _max_p
        elif self.state.state == pulseFreq:
            _pul_f = self.pulse_freq + PULSE_FREQ_ADJ_GAIN*diffValue
            if _pul_f < PULSE_FREQ_ADJ_GAIN:
                _pul_f = PULSE_FREQ_ADJ_GAIN
            self.pulse_freq = round(_pul_f,2)

        self._encoderValue = value

    def get_ref_pressure(self):
        if self.state == selectionMode:
            return 0

        return self.ref_pressure

    def debug(self):
        print(self.state.name,self.valveSM.state.name,self.encoderSM.state.name)

    def _pulse_timer_periodElasped_callback(self,*args):
        self.valvePin.toggle()
        if self.valveSM.state == outputOn:
            self._pulse_timer.init(mode=Timer.ONE_SHOT, freq=self.pulse_freq,callback=self._pulse_timer_periodElasped_callback)

    def _valve_on_handler(self,*args):
        if self.state == simpleMode:
            self.valvePin.on()

        if self.state == pulseMode:
            self._pulse_timer.init(mode=Timer.ONE_SHOT, freq=self.pulse_freq,callback=self._pulse_timer_periodElasped_callback)

    def _valve_off_handler(self,*args):
        if self.state == simpleMode:
            self.valvePin.off()

        if self.state == pulseMode:
            self._pulse_timer.deinit()
            self.valvePin.off()


    def _update_feedback_pressure(self,value):
    
        self.feedback_pressure = (1-self.alpha)*self.feedback_pressure + self.alpha*value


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

    def selectionMode(self,mode):
        self.lcd.fill(0)
        self.lcd.text("Mode Selection",0,0)
        if mode == simpleMode:
            self.lcd.rect(0,1*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
            self.lcd.text("Simple Mode",self.COL_VAR,1*self.ROW_WIDTH,0)
            self.lcd.text("Pulse Mode",self.COL_VAR,2*self.ROW_WIDTH,1)
        elif mode == pulseMode:
            self.lcd.rect(0,2*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
            self.lcd.text("Simple Mode",self.COL_VAR,1*self.ROW_WIDTH,1)
            self.lcd.text("Pulse Mode",self.COL_VAR,2*self.ROW_WIDTH,0)
            

        self._writeScreen()

    def simpleMode(self,sm:AirSupply):
        self.lcd.fill(0)
        self.lcd.text("Simple Mode",0,0)
        
        if sm.encoderSM.state == maintaining:
            self._text_variable(1*self.ROW_WIDTH,"Pressure",str(round(sm.feedback_pressure)),"kPa")
        if sm.encoderSM.state == adjusting:

            if sm.state.state == simplePressure:
                self.lcd.rect(0,1*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
                self._text_variable(1*self.ROW_WIDTH,"REF Pres",str(sm.ref_pressure),"kPa",0)
                self._text_variable(2*self.ROW_WIDTH,"MAX Pres",str(sm.max_pressure),"kPa")
            if sm.state.state == simpleMax:
                self.lcd.rect(0,2*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
                self._text_variable(1*self.ROW_WIDTH,"REF Pres",str(sm.ref_pressure),"kPa")
                self._text_variable(2*self.ROW_WIDTH,"MAX Pres",str(sm.max_pressure),"kPa",0)

        if sm.valveSM.state == outputOn:
            self._writeScreen(GREEN)
        else:
            self._writeScreen(WHITE)


    def pulseMode(self,sm:AirSupply):
        self.lcd.fill(0)
        self.lcd.text("Pulse Mode",0,0)
        
        if sm.encoderSM.state == maintaining:
            self._text_variable(1*self.ROW_WIDTH,"Pressure",str(round(sm.feedback_pressure)),"kPa")
            self._text_variable(2*self.ROW_WIDTH,"Pul Freq",str(sm.pulse_freq),"Hz")
        if sm.encoderSM.state == adjusting:

            if sm.state.state == pulsePressure:
                self.lcd.rect(0,1*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
                self._text_variable(1*self.ROW_WIDTH,"REF Pres",str(sm.ref_pressure),"kPa",0)
                self._text_variable(2*self.ROW_WIDTH,"Pul Freq",str(sm.pulse_freq),"Hz")
                self._text_variable(3*self.ROW_WIDTH,"MAX Pres",str(sm.max_pressure),"kPa")
            if sm.state.state == pulseFreq:
                self.lcd.rect(0,2*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
                self._text_variable(1*self.ROW_WIDTH,"REF Pres",str(sm.ref_pressure),"kPa")
                self._text_variable(2*self.ROW_WIDTH,"Pul Freq",str(sm.pulse_freq),"Hz",0)
                self._text_variable(3*self.ROW_WIDTH,"MAX Pres",str(sm.max_pressure),"kPa")
            if sm.state.state == pulseMax:
                self.lcd.rect(0,3*self.ROW_WIDTH-1,128,self.ROW_WIDTH-1,1,True)
                self._text_variable(1*self.ROW_WIDTH,"REF Pres",str(sm.ref_pressure),"kPa")
                self._text_variable(2*self.ROW_WIDTH,"Pul Freq",str(sm.pulse_freq),"Hz")
                self._text_variable(3*self.ROW_WIDTH,"MAX Pres",str(sm.max_pressure),"kPa",0)

        if sm.valveSM.state == outputOn:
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
        if sm.state == selectionMode:
            self.selectionMode(sm._selectedMode)

        if sm.state == simpleMode:
            self.simpleMode(sm)

        if sm.state == pulseMode:
            self.pulseMode(sm)

    

    



def updatePressureToDAC(dac:dacI2c.DfrobotGP8403,value):
    gain = 10_000/900*3
    offset = 0
    milli_volt_command = int(gain*value+offset)
    
    dac.set_dac_out_voltage(milli_volt_command, 0)

def readPressureFromADC(adc:ADC):
    gain = 1/65536*3.3
    offset = -1
    gain2 = 1_000/4
    val = (adc.read_u16())*gain+offset
    pressure = gain2*val
    
    return pressure


if __name__ == "__main__":

    pin.SOLENOID_Pin.off()

    spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
    lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
    np = NeoPixel(pin.LCD_D5,3)

    knob = Knob(QEnc_Pio_4((pin.ENC_A,pin.ENC_B)),isReversed=True,stop_changing_interval_ms=1000)
    button = Button(pin.ENC_BTN)

    airSupply = AirSupply("Airsupply",valvePin=pin.SOLENOID_Pin)
    asScreen = AirSupplyScreen(lcd,np)
    # Add all states, marking 'mode_selection' as the initial state
    dac = dacI2c.DfrobotGP8403(0x58, pin.DAC_SCL_Pin, pin.DAC_SDA_Pin,400_000)
    dac.set_dac_out_range(dacI2c.OUTPUT_RANGE_10V) # 5V=5000mV, 10V=10000mV
    dac.set_dac_out_voltage(0, 0) # mV

    pressureAdc = ADC(pin.PRESSURE_ADC_Pin)


    button.pressed_callback=airSupply.pressCallback
    button.double_pressed_callback=airSupply.doublePressCallback
    button.pressed_and_hold_callback=airSupply.pressAndHoldCallback
    knob.is_changing=airSupply.encoderChangeCallback
    # knob.stop_changing=airSupply.encoderMaintainCallback

    
    airSupply.initialize()    
    # airSupply.pressCallback()
    # airSupply.doublePressCallback()
    # airSupply.encoderChangeCallback(knob)
    # airSupply.doublePressCallback()

    while True:

        
        # airSupply.debug()
        
        airSupply._updateEncoder(round(knob.value()/4))
        airSupply._update_feedback_pressure(readPressureFromADC(pressureAdc))
        updatePressureToDAC(dac,airSupply.get_ref_pressure())
        asScreen.show(airSupply)

        # airSupply.debug()

        # print(airSupply.valveSM.state)
        time.sleep(0.2)