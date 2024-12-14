from QEnc_Pio_4 import QEnc_Pio_4
from machine import Timer
from time import ticks_ms


class Knob:
    def __init__(self,quadrature_encoder,timer=Timer(),read_freq=500,stop_changing_interval_ms=500,isReversed=False):
        self.qEnc = quadrature_encoder
        self.timer = timer

        self.is_changing = None
        self.stop_changing = None
        self.stop_changing_interval_ms = stop_changing_interval_ms

        self.stored_value = 0
        self.dir = 0
        self._value = 0
        self._lastTick = 0

        if isReversed:
            self.reverse = -1
        else:
            self.reverse = 1

        self.state = "MAINTAIN"

        self.timer.init(mode=Timer.PERIODIC,freq=read_freq,callback=self._update)

    def _update(self,tim):

        newValue = self.qEnc.read()

        ## if reverse -> self.reverse = -1
        self.stored_value += self.reverse*(newValue-self._value) 
        if newValue-self._value>0:
            self.dir = 1*self.reverse
        elif newValue-self._value<0:
            self.dir = -1*self.reverse
        else:
            self.dir = 0

        if newValue == self._value:
            if self.state == "CHANGING":
                if ticks_ms()-self._lastTick > self.stop_changing_interval_ms:
                    self.state = "MAINTAIN"
                    self._stop_changing_handler()        
        else:
            self._lastTick = ticks_ms()

            if self.state == "MAINTAIN":
                self.state  = "CHANGING"
                self._is_changing_handler()        

        self._value = newValue
        
        

    def _is_changing_handler(self):
        if self.is_changing is not None:
            self.is_changing(self)

    def _stop_changing_handler(self):
        if self.stop_changing is not None:
            self.stop_changing(self)

    def value(self):
        return self.stored_value
    
    def set(self,value):
        self.stored_value = value




if __name__ == "__main__":
    
    import config.pins as pin
    import time
    
    
    encoder = QEnc_Pio_4((pin.ENC_A,pin.ENC_B))
    knob = Knob(encoder)

    knob.is_changing = lambda:print("CHANGING") # type: ignore
    knob.stop_changing = lambda:print("MAINTAINING") # type: ignore


    while True:
        # print(knob.value())
        time.sleep(0.2)