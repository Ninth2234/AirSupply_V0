from asyncio import sleep
import time
from pysm import State, StateMachine, Event
from Button import Button
import config.pins as pin
from ST7567 import ST7567 as LcdScreen
from machine import SPI
from neopixel import NeoPixel
from QEnc_Pio_4 import QEnc_Pio_4
from machine import Timer,ADC,UART
import DfrobotGP8403 as dacI2c
from CommandParser import CommandParser
import sys, select

GREEN   = (255,0,0)
RED     = (0,255,0)
WHITE   = (255,255,255)
BLUE    = (0,0,255)

DEFAULT_REF_PRESSURE = 5
DEFAULT_MAX_PRESSURE = 200
MIN_TOTAL_PRESSURE   = 5 ## kPa, set minimum pressure to avoid uncontrollable pressure for SMC ITV2030
MAX_TOTAL_PRESSURE   = 1000
DEFAULT_PULSE_FREQ   = 1

KNOB_GAIN_PRESSURE   = 10

PULSE_FREQ_ADJ_GAIN  = 0.1
PULSE_FREQ_MIN       = 0.1

MAX_REGULATOR_VOLTAGE = 10      ## V
MAX_REGULATOR_PRESSURE = 900   ## kPa

MAX_ADC_VOLTAGE = 5             ## V
MIN_ADC_VOLTAGE = 1             ## V
MAX_ADC_PRESSURE = 900       ## kPa
MIN_ADC_PRESSURE = 0            ## kPa


def send_response(msg:str):
    uart.write(msg+"\n")

def signum(x):
    return 1 if x > 0 else -1 if x < 0 else 0

default_airSupplyData = {
    "ref_pres": DEFAULT_REF_PRESSURE,
    "pres": 0.0,
    "freq": DEFAULT_PULSE_FREQ,
    "max_pres":DEFAULT_MAX_PRESSURE,
    "offset_pres":0.0
}

airSupplyData = default_airSupplyData.copy()

class KnobFsm(StateMachine):
    """KnobFsm capture the state changing and maintaining of knob

    Args:
        StateMachine (_type_): _description_
    """

    MAINTAINING = "MAINTAINING"
    CHANGING = "CHANGING"

    def __init__(self, encoder:QEnc_Pio_4, update_period_ms=100, still_interval_ms=1000):
        self.encoder = encoder
        
        self._incrementValue = 0
        self._encoderValue = self.encoder.read()
        self._last_tick_change = time.ticks_ms()
        self.still_interval_ms = still_interval_ms

        super().__init__("knob_fsm")
        
        
        state_names = [self.MAINTAINING, self.CHANGING]
        self._states = {name: State(name) for name in state_names}
        
        event_names = ["timeTrig", "doublePressed"]
        self._events = {name: Event(name) for name in event_names}

        [self.add_state(state) for state in self._states.values()]
        self.set_initial_state(self._states[self.MAINTAINING])
        self.add_transition(self._states[self.MAINTAINING],
                            self._states[self.CHANGING],
                            ["timeTrig"],
                            condition=self._isEncoderChange)
        
        self.add_transition(self._states[self.MAINTAINING],
                            self._states[self.CHANGING],
                            ["doublePressed"])
        
        self.add_transition(self._states[self.CHANGING],
                            self._states[self.MAINTAINING],
                            ["timeTrig"],
                            condition=self._isStill)
        
        self._states[self.CHANGING].handlers = {'enter':self.extendChangeTimeOut}
        self.timer = Timer()
        self.timer.init(period=update_period_ms, mode=Timer.PERIODIC, callback=self._timer_trigger)

    def _timer_trigger(self,*args):
        self.dispatch(self._events["timeTrig"])
    
        
    def _isEncoderChange(self,*args):
        newValue = int(self.encoder.read()/4)
        self._incrementValue += newValue-self._encoderValue
        if self._encoderValue != newValue:
            self._encoderValue = newValue
            return True
        return False
    
    def _isStill(self,*args):
        if self._isEncoderChange():
            self.extendChangeTimeOut()
            return False
        
        
        if time.ticks_ms() - self._last_tick_change > self.still_interval_ms:
            return True
        
    def extendChangeTimeOut(self,*args):
        # if self.state == self._states[self.CHANGING]:
        self._last_tick_change = time.ticks_ms()

    
    def peak(self):
        return self._incrementValue
    
    def read(self):
        value = self._incrementValue
        self._incrementValue = 0
        ##TODO datarace chekcing with _isEncoderChange
        return value
    

class SlideMenu:
    def __init__(self, items, circular=True):
        """
        Initialize the menu.

        Args:
            items (list): A list of menu items (strings).
            on_select (callable): A callback function to call when an item is selected. 
                                  The function should accept the selected item's name as an argument.
        """
        self.items = items
        self.current_index = 0
        self.circular = circular

    def on_rotate(self, direction):
        """
        Handle rotary encoder rotation.

        Args:
            direction (int): The rotation direction, where -1 is down and 1 is up.
        """
        if self.circular:
            self.current_index = (self.current_index + direction) % len(self.items)
        else:
            self.current_index = (self.current_index + direction)
            self.current_index = min(self.current_index,len(self.items)-1)
            self.current_index = max(self.current_index,0)
        

    def get_current_selection(self):
        return self.items[self.current_index]


class PulseMode(StateMachine):
    def __init__(self,solenoidPin,trigEventName = "pressed"):
        self.name = "pulse"
        self.pin = solenoidPin
        self.trigEventName = trigEventName
        super().__init__(self.name)

        self._createOnOffFsm()
        

        self.vars = ["pres","freq","max_pres"]
        self.values = airSupplyData
        
        self.menu = SlideMenu(self.vars)

        self.timer = Timer()

    def _createOnOffFsm(self):
        state_names = ["ON", "OFF"]
        self._states = {name: State(name) for name in state_names}
        
        [self.add_state(state) for state in self._states.values()]
        self.set_initial_state(self._states["OFF"])

        self.add_transition(self._states["ON"],
                            self._states["OFF"],
                            [self.trigEventName])
        
        self.add_transition(self._states["OFF"],
                            self._states["ON"],
                            [self.trigEventName])

        self._states["ON"].handlers = {'enter':self.on}
        self._states["OFF"].handlers = {'enter':self.off}

    def getSelectedVar(self):
        return self.vars[self.menu.current_index]
    
    def adjustValueBy(self,var_name,value):
        
        if var_name == "pres":
            oldValue = self.values["ref_pres"]
            newValue = oldValue+value
            newValue = max(newValue,MIN_TOTAL_PRESSURE)
            newValue = min(newValue,self.values["max_pres"])
            self.values["ref_pres"] = newValue
        elif var_name == "max_pres":
            oldValue = self.values["max_pres"]
            newValue = oldValue+value
            newValue = max(newValue,MIN_TOTAL_PRESSURE)
            self.values[var_name] = newValue

            self.values["ref_pres"] = min(self.values["ref_pres"],newValue) # prevent ref_pres exceed max_pres

        elif var_name == "freq":
            oldValue = self.values["freq"]
            newValue = oldValue+value*PULSE_FREQ_ADJ_GAIN
            # newValue = min(newValue,self.values["freq"])
            newValue = max(newValue,PULSE_FREQ_MIN)
            self.values[var_name] = round(newValue,2) # type: ignore

    def timer_cb(self,*args):
        self.pin.toggle()
        if self.state == self._states["ON"]:
            self.timer.init(mode=Timer.ONE_SHOT, freq=self.values["freq"]*2,callback=self.timer_cb)

    def on(self,*args):
        self.timer.init(mode=Timer.ONE_SHOT, freq=self.values["freq"]*2,callback=self.timer_cb)

    def off(self,*args):
        self.pin.off()
        self.timer.deinit()


class ScreenManager:
    xT = 0
    yT = 4

    xC = 7
    yC = 20

    yInc = 14
    
    xUnit = 103
    ROW_WIDTH = yInc
    def __init__(self,lcd:LcdScreen):
        self.lcd = lcd
        self.timer = Timer()

        self._blinkOn = 0
        self._blinkPeriod = 100
        self.timer.init(mode=Timer.ONE_SHOT,period=self._blinkPeriod,callback=self.timer_cb)

    def timer_cb(self,*args):
        self._blinkOn = (self._blinkOn+1)%2
        if self._blinkOn == 0:
            self.timer.init(mode=Timer.ONE_SHOT,period=400,callback=self.timer_cb)
        else:
            self.timer.init(mode=Timer.ONE_SHOT,period=200,callback=self.timer_cb)

    def _writeTopic(self,string):
        self.lcd.text(string,self.xT,self.yT)

    
    def _writeVar(self,row_px,var_name:str,str_value:str,unit_name:str,color=1):
        size_value = len(str_value)
        
        self.lcd.text(var_name,self.xC,row_px,color)
        self.lcd.text(str_value,self.xUnit-size_value*8-2,row_px,color)
        self.lcd.text(unit_name,self.xUnit,row_px,color)

    def _writeHighlight(self,idx):
        self.lcd.rect(0,idx*self.yInc-3+self.yC,128,self.ROW_WIDTH-1,1,True)

    def displaySimpleMode(self,pressure):
        self.lcd.fill(0)
        
        self._writeTopic("SIMPLE MODE")
        self._writeVar(self.yC,"PRES",str(pressure),"kPa")

    def displayPulseMode(self,pressure,freq):
        self.lcd.fill(0)
        
        self._writeTopic("PULSE MODE")
        
        self._writeVar(self.yC,"PRES",str(pressure),"kPa")     
        self._writeVar(self.yC+self.yInc,"FREQ",str(freq),"Hz")     

    def displaySimpleAdjust(self,mode):
        self.lcd.fill(0)
        
        self._writeTopic("SIMPLE MODE")
        
        vars = ["PRES","MAX PRES"]
        values = [mode.values[var] for var in ["ref_pres","max_pres"]]
        units = ["kPa","kPa"]
        
        selectIdx = mode.menu.current_index
        
        self._writeHighlight(selectIdx)
        for i in range(len(vars)):
            color = 0 if selectIdx == i else 1
            self._writeVar(self.yC+self.yInc*i, vars[i], str(values[i]),units[i],color)
        self._writeVar(self.yC+self.yInc*selectIdx,"",str(values[selectIdx]),"",self._blinkOn)

    def displayPulseAdjust(self,mode):
        self.lcd.fill(0)
        
        self._writeTopic("PULSE MODE")
        
        vars = ["PRES","FREQ","MAX PRES"]
        values = [mode.values[var] for var in ["ref_pres","freq","max_pres"]]
        units = ["kPa","Hz","kPa"]
        
        selectIdx = mode.menu.current_index
        
        self._writeHighlight(selectIdx)
        for i in range(len(vars)):
            color = 0 if selectIdx == i else 1
            self._writeVar(self.yC+self.yInc*i, vars[i], str(values[i]),units[i],color)

        

    def displaySelectionMenu(self,selectionMode):
        self.lcd.fill(0)
        self._writeTopic("MODE SELECTION")
        menuItems = ["SIMPLE","PULSE"]
        
        selectIdx = selectionMode.menu.current_index
        self._writeHighlight(selectIdx)
        for i,var in enumerate(menuItems):
            color = 0 if selectIdx == i else 1
            self.lcd.text(var,self.xC,self.yC+i*self.yInc,color)


class SelectionMode(StateMachine):
    def __init__(self):
        self.name = "menu"
        super().__init__(self.name)
        self.menu = SlideMenu(["SimpleMode","PulseMode"],False)

class SimpleMode(StateMachine):
    def __init__(self,solenoidPin,trigEventName = "pressed"):
        self.name = "simple"
        self.pin = solenoidPin
        self.trigEventName = trigEventName
        super().__init__(self.name)
        self._createOnOffFsm()

        
        self.vars = ["pres","max_pres"]
        self.values = airSupplyData
        self.menu = SlideMenu(self.vars)

    def _createOnOffFsm(self):
        state_names = ["ON", "OFF"]
        self._states = {name: State(name) for name in state_names}
        
        [self.add_state(state) for state in self._states.values()]
        self.set_initial_state(self._states["OFF"])

        self.add_transition(self._states["ON"],
                            self._states["OFF"],
                            [self.trigEventName])
        
        self.add_transition(self._states["OFF"],
                            self._states["ON"],
                            [self.trigEventName])

        self._states["ON"].handlers = {'enter':self.on}
        self._states["OFF"].handlers = {'enter':self.off}
        


    def getSelectedVar(self):
        return self.vars[self.menu.current_index]
    
    def adjustValueBy(self,var_name,value):
        
        if var_name == "pres":
            oldValue = self.values["ref_pres"]
            newValue = oldValue+value
            newValue = max(newValue,MIN_TOTAL_PRESSURE)
            newValue = min(newValue,self.values["max_pres"])
            self.values["ref_pres"] = newValue
        else:
            oldValue = self.values["max_pres"]
            newValue = oldValue+value
            newValue = max(newValue,0)
            self.values[var_name] = newValue

            self.values["ref_pres"] = min(self.values["ref_pres"],newValue) # prevent ref_pres exceed max_pres

    def on(self,*args):
        self.pin.on()

    def off(self,*args):
        self.pin.off()

    


simpleMode = SimpleMode(pin.SOLENOID_Pin,"pressed")
pulseMode = PulseMode(pin.SOLENOID_Pin,"pressed")
selectionMode = SelectionMode()



class AirSupply(StateMachine):
    def __init__(self):
        self.name = "AirSupply"
        self.values = airSupplyData
        super().__init__(self.name)



        selectionMode.menu.get_current_selection()
        self.add_state(selectionMode,True)
        self.add_state(simpleMode)
        self.add_state(pulseMode)
        self.add_transition(simpleMode,selectionMode,["pressAndHold"])
        self.add_transition(pulseMode,selectionMode,["pressAndHold"])
        self.add_transition(selectionMode,pulseMode,["pressed"],
                        condition=lambda*args:"PulseMode"==selectionMode.menu.get_current_selection())
        self.add_transition(selectionMode,simpleMode,["pressed"],
                        condition=lambda*args:"SimpleMode"==selectionMode.menu.get_current_selection())
        
        selectionMode.handlers = {'enter':self._enter_selection_mode_cb}
        
        self.initialize()
    
    def _enter_selection_mode_cb(self,*args):
        
        for key in default_airSupplyData:
            self.values[key] = default_airSupplyData[key]

    def _cmd_SET(self,**kwargs):
        if len(kwargs)==0:
            raise ValueError(f"Invalid key '{}'. Allowed keys are: {list(self.values.keys())}")
        
        for key in kwargs.keys():
            if key not in self.values.keys():
                raise ValueError(f"Invalid key '{key}'. Allowed keys are: {list(self.values.keys())}")
            
        for key,value in kwargs.items():
            if key == "ref_pres":
                self.values[key] = int(value)
            if key == "max_pres":
                self.values[key] = int(value)
            if key == "freq":
                self.values[key] = round(float(value),1)

    def _mode(self,**kwargs):
        args = kwargs.get("args","")
        
        if len(args)==0:
            # read mode
            current_mode = self.state.name
            send_response(f"mode = {current_mode}")
            return current_mode
        else:
            # set mode
            mode = args[0].lower()
            if mode == "simple":
                self.dispatch(Event("pressAndHold"))
                selectionMode.menu.current_index = 0
                self.dispatch(Event("pressed"))
                self._enter_states(Event("cmd_input"),self.state,simpleMode)
                
            elif mode == "pulse":
                self.dispatch(Event("pressAndHold"))
                selectionMode.menu.current_index = 1
                self.dispatch(Event("pressed"))
                self._enter_states(Event("cmd_input"),self.state,pulseMode)
                
            else:
                raise ValueError(f"Invalid mode '{mode}'. Allowed modes are: 'simple', 'pulse'")

    def _cmd_SIMPLE_MODE(self,**kwargs):
        self.dispatch(Event("pressAndHold"))
        selectionMode.menu.current_index = 0
        self.dispatch(Event("pressed"))
        self._enter_states(Event("cmd_input"),self.state,simpleMode)
    
    def _cmd_PULSE_MODE(self,**kwargs):
        self.dispatch(Event("pressAndHold"))
        selectionMode.menu.current_index = 1
        self.dispatch(Event("pressed"))

    def _cmd_pref(self,**kwargs):
        args = kwargs.get("args","")
        
        if len(args)==0:
            # read mode
            send_response(f"pref = {airSupplyData['ref_pres']}")
            
        else:
            # set mode
            value = int(args[0].lower())
            airSupplyData['ref_pres'] = max(value,MIN_TOTAL_PRESSURE)

    def _cmd_pmax(self,**kwargs):
        args = kwargs.get("args","")
        
        if len(args)==0:
            # read mode
            send_response(f"pmax = {airSupplyData['max_pres']}")
        else:
            # set mode
            value = int(args[0].lower())
            airSupplyData['max_pres'] = value

    def _cmd_OPEN(self,**kwargs):
        if self.state == selectionMode:
            return
        self.state._enter_states(Event("cmd_input"),self.state,self.state._states["ON"])

    def _cmd_CLOSE(self,**kwargs):
        if self.state == selectionMode:
            return
        self.state._enter_states(Event("cmd_input"),self.state,self.state._states["OFF"])

    def _cmd_home(self,**kwargs):

        airSupplyData["ref_pres"] = DEFAULT_REF_PRESSURE
        airSupplyData["freq"] = DEFAULT_PULSE_FREQ 
        airSupplyData["max_pres"] = DEFAULT_MAX_PRESSURE
        airSupplyData["pres"] = 0.0

        self.dispatch(Event("pressAndHold"))
        return
    
    def _cmd_offs(self,**kwargs):

        current_pressure = pressure_read_hyst.update(round(pressure_read_lowpass.read()))
        self.values["offset_pres"] = -1*current_pressure
        return

    def _cmd_freq(self,**kwargs):
        args = kwargs.get("args","")
        
        if len(args)==0:
            # read mode
            send_response(f'freq = {self.values["freq"]}')
        else:
            # set mode
            value = float(args[0].lower())
            self.values['freq'] = round(value,1)

    def _cmd_output(self, **kwargs):

        args = kwargs.get("args","")

        if len(args)==0:
            raise ValueError("Valve command requires an argument: 'on' or 'off'")

        action = args[0].lower()
        if action == "on":
            self._cmd_OPEN()
        elif action == "off":
            self._cmd_CLOSE()
        else:
            raise ValueError(f"Invalid action '{action}'. Allowed actions are: 'on', 'off'")
        
    def _cmd_GET_PRESSURE(self,**kwargs):
        send_response(f'pres = {self.values["pres"]}')
    
    def _cmd_VERSION(self,**kwargs):
        version = "Air Supply V1.1"
        send_response(f"vers:{version}")
        


def get_pressure(adc_v):
    value = (adc_v-MIN_ADC_VOLTAGE)/(MAX_ADC_VOLTAGE-MIN_ADC_VOLTAGE)*(MAX_ADC_PRESSURE-MIN_ADC_PRESSURE)
    return value


def set_pressure(dac:dacI2c.DfrobotGP8403,presRef):
    
    mV_value = presRef/MAX_REGULATOR_PRESSURE*MAX_REGULATOR_VOLTAGE*1000

    mV_value = mV_value%5000 ##safety limit to 5V output if 5.1 V is set, the output will be 0.1 V
    dac.set_dac_out_voltage(mV_value,0)
        

        
class LowPassFilter:
    def __init__(self, alpha, initial_value=0.0):
        """
        Low-pass filter using an exponential moving average (EMA).

        :param alpha: Smoothing factor (0 < alpha < 1). Smaller values = smoother.
        :param initial_value: Initial filter output.
        """
        self.alpha = alpha
        self.filtered_value = initial_value

    def update(self, input_value):
        """
        Updates the filtered value based on the new input.

        :param input_value: The new input reading.
        :return: Filtered output.
        """
        self.filtered_value = self.alpha * input_value + (1 - self.alpha) * self.filtered_value
        return self.filtered_value

    def read(self):
        return self.filtered_value

class HysteresisFilter:
    def __init__(self, band, initial_value=0):
        """
        Hysteresis controller with a band around a center point.

        :param center: The midpoint of the hysteresis band.
        :param band: The total width of the hysteresis band.
        :param initial_state: The initial state (default False).
        """
        self.value = initial_value
        self.half_band = band / 2  # Half-band on each side


    def update(self, input_value):
        """
        Updates the state based on the input value.

        :param input_value: The current input reading.
        :return: Updated state.
        """
        if input_value > self.value + self.half_band:
            self.value = input_value    
    
        elif input_value < self.value - self.half_band:
            self.value = input_value    
            
        return self.value

    def read(self):
        return self.value
        






machine = AirSupply()
def double_press_callback(*args):
    if machine.state == simpleMode:
        simpleMode.menu.on_rotate(1)
    elif machine.state == pulseMode:
        pulseMode.menu.on_rotate(1)
    knob.dispatch(Event("doublePressed"))
    knob.extendChangeTimeOut()


LCD_STATE = False

def lcd_display_cb(*args):
    global LCD_STATE
    LCD_STATE = True

        

if __name__ == "__main__":

    pin.SOLENOID_Pin.off()

    spi = SPI(1,baudrate=5_000_000, polarity=1, phase=1, sck=pin.LCD_SPI_SCK, mosi=pin.LCD_SPI_MOSI,miso=pin.LCD_SPI_MISO)#under 20Mhz is OK
    lcd = LcdScreen(spi,a0=pin.LCD_RS,cs=pin.LCD_EN,rst=pin.LCD_D4,elecvolt=0x2F,regratio=0x03,invX=False,invY=True,invdisp=False)
    np = NeoPixel(pin.LCD_D5,3)

    encoder = QEnc_Pio_4((pin.ENC_A,pin.ENC_B))
    button = Button(pin.ENC_BTN)

    lcd_trigget_timer = Timer(-1)
    lcd_trigget_timer.init(mode=Timer.PERIODIC,freq=10,callback=lcd_display_cb)

    dac = dacI2c.DfrobotGP8403(0x58, pin.DAC_SCL_Pin, pin.DAC_SDA_Pin,400_000)
    dac.set_dac_out_range(dacI2c.OUTPUT_RANGE_5V) # 5V=5000mV, 10V=10000mV
    dac.set_dac_out_voltage(0, 0) # mV

    pressureAdc = ADC(pin.PRESSURE_ADC_Pin)
    
    pressure_read_lowpass = LowPassFilter(0.1)
    pressure_read_hyst = HysteresisFilter(4)
    
    knob = KnobFsm(encoder)
    knob.initialize()

    screen = ScreenManager(lcd)

    button.pressed_and_hold_enter_callback = lambda *args: machine.dispatch(Event("pressAndHold"))
    button.pressed_callback = lambda *args: machine.dispatch(Event("pressed"))
    button.double_pressed_callback = double_press_callback

    cmdParser = CommandParser()
    # cmdParser.register_command("SET",           machine._cmd_SET,           "Set the variable with given key")
    # cmdParser.register_command("SIMPLE_MODE",   machine._cmd_SIMPLE_MODE,   "Set airsupply to simple mode")
    # cmdParser.register_command("PULSE_MODE",    machine._cmd_PULSE_MODE,    "Set airsupply to pulse mode")
    # cmdParser.register_command("OPEN",          machine._cmd_OPEN,          "Open valve")
    # cmdParser.register_command("CLOSE",         machine._cmd_CLOSE,         "Close valve")
    cmdParser.register_command("mode",          machine._mode,         "Set or read system mode")
    cmdParser.register_command("pres",          machine._cmd_GET_PRESSURE,  "Read current feedback pressure in kPa")
    cmdParser.register_command("vers",          machine._cmd_VERSION,       "Report firmware version")
    cmdParser.register_command("pref",          machine._cmd_pref,          "Set or read reference pressure in kPa")    
    cmdParser.register_command("pmax",          machine._cmd_pmax,          "Set or read maximum pressure in kPa")
    cmdParser.register_command("valv",         machine._cmd_output,        "Set output state on/off" )
    cmdParser.register_command("freq",          machine._cmd_freq,          "Set or read pulse frequency in Hz")
    cmdParser.register_command("home",          machine._cmd_home,          "Go to mode selection and reset all parameters to default")
    cmdParser.register_command("offs",          machine._cmd_offs,          "Set current feedback pressure to zero reference")
    cmdParser.send_response = send_response
    cmdParser.on_parse_success = lambda *args: send_response("ok")

    cmdParser.invalid_cmd = lambda cmd: send_response(f"Error: unrecoginzed command '{cmd.upper()}'")

    uart = UART(0, baudrate=115200, tx=pin.UART_TX_Pin,rx=pin.UART_RX_Pin)

    while True:

        value = -1*knob.read()
        
        if uart.any()>0:
            terminal_input = uart.readline()
            if terminal_input:
                cmd = terminal_input.decode().strip()
                print(">>>",cmd)
                if len(cmd)>0:
                    cmdParser.parse(cmd)
                

        
        read_pres = round(get_pressure(pressureAdc.read_u16()/65535*3.3))
        pressure_read_lowpass.update(read_pres)

        ## read pressure from the feedback sensor
        machine.values["pres"] = pressure_read_hyst.update(round(pressure_read_lowpass.read())) + machine.values["offset_pres"]
        
        
        
        if knob.state == knob._states[knob.CHANGING]:
            if machine.state == simpleMode:
                var_name = simpleMode.getSelectedVar()
                simpleMode.adjustValueBy(var_name,value)
            
            if machine.state == pulseMode:
                var_name = pulseMode.getSelectedVar()
                pulseMode.adjustValueBy(var_name,value)

            if machine.state == selectionMode:
                selectionMode.menu.on_rotate(signum(value))

        
        if machine.state == simpleMode:
            if simpleMode.state == simpleMode._states["ON"]:
                np[0] = GREEN
            else:
                np[0] = WHITE
        elif machine.state == pulseMode:
            if pulseMode.state == pulseMode._states["ON"]:
                np[0] = GREEN
            else:
                np[0] = WHITE
        elif machine.state == selectionMode:
            np[0] = WHITE
        np.write()

        if machine.state == selectionMode:
            set_pressure(dac,0.0)
        else:
            set_pressure(dac,machine.values["ref_pres"])    

        
        if knob.state == knob._states[knob.MAINTAINING]:
            if machine.state == simpleMode:
                screen.displaySimpleMode(simpleMode.values["pres"])
            elif machine.state == pulseMode:
                screen.displayPulseMode(pulseMode.values["pres"],pulseMode.values["freq"])
        else:
            if machine.state == simpleMode:
                screen.displaySimpleAdjust(simpleMode)
            elif machine.state == pulseMode:
                screen.displayPulseAdjust(pulseMode)
        
        if machine.state == selectionMode:
            screen.displaySelectionMenu(selectionMode)
            
        
        if LCD_STATE:
            lcd.show()
            LCD_STATE = False
        
        
        