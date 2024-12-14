
from machine import Timer,Pin

HOLD_DURATION = 750  # Time in ms to detect press-and-hold
DOUBLE_PRESS_INTERVAL = 200  # Max time in ms between presses for double-press


class Button:
    def __init__(self,pin:Pin,timer:Timer=Timer(),isReversed=False):
        self.pin = pin
        self.timer = timer
        self.isReversed = isReversed
        
        self.pin.irq(trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING, handler=self.button_handler)
        self._state = "IDLE"
        self.pressed_callback = None
        self.double_pressed_callback = None
        self.pressed_and_hold_callback = None

    def button_handler(self,pin):
        if self.pin.value() != self.isReversed:
            ## BUTTON PRESSED
            if self._state == "FIRST_PRESSED":
                ## first press release
                self._state = "WAIT_DOUBLE"
                self.timer.deinit() ## deinit for wait_hold_timeout_handler
                self.timer.init(mode=Timer.ONE_SHOT, period=DOUBLE_PRESS_INTERVAL,callback=self.wait_double_timeout_hanlder)
            
            if self._state == "WAIT_RELEASE_DOUBLE":
                self._state = "IDLE"
                self.double_press_handler()
                
        else:
            ## BUTTON RELEASED
            if self._state == "IDLE":
                self._state =  "FIRST_PRESSED"
                self.timer.init(mode=Timer.ONE_SHOT, period=HOLD_DURATION,callback=self.wait_hold_timeout_handler)

            if self._state == "WAIT_DOUBLE":
                self.timer.deinit() ## deinit for wait_double_timeout_hanlder
                self._state = "WAIT_RELEASE_DOUBLE"
            

    def wait_hold_timeout_handler(self,tim):        
        self._state = "IDLE"
        # print("press and hold")
        if self.pressed_and_hold_callback is not None:
            self.pressed_and_hold_callback()
        

    def wait_double_timeout_hanlder(self,tim):
        self._state = "IDLE"
        if self.pressed_callback is not None:
            self.pressed_callback()

    def double_press_handler(self):
        self._state = "IDLE"  
        if self.double_pressed_callback is not None:
            self.double_pressed_callback()
        

if __name__ == "__main__":
    from config.pins import ENC_BTN
    
    button = Button(ENC_BTN)
    button.pressed_callback = lambda: print("PRESSED") # type: ignore
    button.double_pressed_callback = lambda: print("DOUBLE PRESSED") # type: ignore
    button.pressed_and_hold_callback = lambda: print("HOLD") # type: ignore
    while True:
        ...