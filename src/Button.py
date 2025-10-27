
from machine import Timer,Pin

HOLD_DURATION = 750  # Time in ms to detect press-and-hold
DOUBLE_PRESS_INTERVAL = 200  # Max time in ms between presses for double-press

"""
    Button with single-press / double-press / press-and-hold trigger/states

    the button model with finite state machine
        - single-press is event
        - double-press is event
        - press and hold is state with
            - enter event
            - exit event

    There are five state
        -"RELEASE"
        -"AFTER_FIRST_PRESSED"
        -"WAIT_RELEASE_DOUBLE"
        -"AFTER_FIRST_RELEASED"
        -"PRESS_AND_HOLD"

    the button start with "RELEASE" state

    after signal edge detect transition to "AFTER FIRST PRESSED"
    If the button is hold long enough, it transit to "PRESS_AND_HOLD" and then wait to be released.
    In this transition enter and exit event are dispatch.

    If the button is release before enter "PRESS_AND_HOLD", it go to "AFTER_FIRST_RELEASE".
    This point is a junction to determine between double-press or single-press.
    If the button is not press in DOUBLE_PRESS_INTERVAL it is a single-press so single-press event is trigger.
    If the button is pressed before DOUBLE_PRESS_INTERVAL, it is double-press, double-press trigger 
    after button is released for second time.
"""
class Button:
    RELEASE                 = "RELEASE"
    AFTER_FIRST_PRESSED     = "AFTER_FIRST_PRESSED"
    WAIT_RELEASE_DOUBLE     = "WAIT_RELEASE_DOUBLE"
    AFTER_FIRST_RELEASED    = "AFTER_FIRST_RELEASED"
    PRESS_AND_HOLD          = "PRESS_AND_HOLD"
    def __init__(self,pin:Pin,timer:Timer=Timer(),isReversed=False):
        self.pin = pin
        self.timer = timer
        self.isReversed = isReversed
        
        self.pin.irq(trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING, handler=self.button_handler)
        self._state = Button.RELEASE
        self.pressed_callback = None
        self.double_pressed_callback = None
        self.pressed_and_hold_enter_callback = None
        self.pressed_and_hold_exit_callback = None

    def button_handler(self,pin):
        if self.pin.value() != self.isReversed:
            ## BUTTON RELEASED
            if self._state == Button.AFTER_FIRST_PRESSED:
                ## first press release
                self._state = Button.AFTER_FIRST_RELEASED
                self.timer.deinit() ## deinit for wait_hold_timeout_handler
                self.timer.init(mode=Timer.ONE_SHOT, period=DOUBLE_PRESS_INTERVAL,callback=self.wait_double_timeout_hanlder)
            
            if self._state == Button.WAIT_RELEASE_DOUBLE:
                self._state = Button.RELEASE
                self.double_press_handler()
            if self._state == Button.PRESS_AND_HOLD:
                self._state = Button.RELEASE
                if self.pressed_and_hold_exit_callback is not None:
                    self.pressed_and_hold_exit_callback()

        else:
            ## BUTTON PRESSED
            if self._state == Button.RELEASE:
                self._state =  Button.AFTER_FIRST_PRESSED
                self.timer.init(mode=Timer.ONE_SHOT, period=HOLD_DURATION,callback=self.wait_hold_timeout_handler)

            if self._state == Button.AFTER_FIRST_RELEASED:
                self.timer.deinit() ## deinit for wait_double_timeout_hanlder
                self._state = "WAIT_RELEASE_DOUBLE"
            
            

    def wait_hold_timeout_handler(self,tim):        
        self._state = Button.PRESS_AND_HOLD
        # print("press and hold")
        if self.pressed_and_hold_enter_callback is not None:
            self.pressed_and_hold_enter_callback()
        

    def wait_double_timeout_hanlder(self,tim):
        self._state = Button.RELEASE
        if self.pressed_callback is not None:
            self.pressed_callback()

    def double_press_handler(self):
        self._state = Button.RELEASE  
        if self.double_pressed_callback is not None:
            self.double_pressed_callback()
        

if __name__ == "__main__":
    from config.pins import ENC_BTN
    
    button = Button(ENC_BTN)
    button.pressed_callback = lambda: print("PRESSED") # type: ignore
    button.double_pressed_callback = lambda: print("DOUBLE PRESSED") # type: ignore
    button.pressed_and_hold_enter_callback = lambda: print("HOLD") # type: ignore
    from time import sleep
    while True:
        print(">>",button._state)
        sleep(0.3)
        