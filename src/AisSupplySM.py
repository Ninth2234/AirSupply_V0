from config import pins as pin
from QEnc_Pio_4 import QEnc_Pio_4 as QuadratureEncoder
from Button import Button
from neopixel import NeoPixel
import time






from pysm import State, StateMachine, Event




def on_enter(state, event):
    print("enter")
    time.sleep(0.1)

def on_exit(state, event):
    print("exit")
    time.sleep(0.1)

on = State('on')
off = State('off')

sm = StateMachine('sm')
sm.add_state(on, initial=True)
sm.add_state(off)

sm.add_transition(on, off, events=['off'])
sm.add_transition(off, on, events=['on'])

on.handlers = {'enter': on_enter, 'exit': on_exit}
off.handlers = {'enter': on_enter, 'exit': on_exit}

sm.initialize()

assert sm.state == on
sm.dispatch(Event('off'))
assert sm.state == off
sm.dispatch(Event('on'))
assert sm.state == on



# def move_cursor(row, col):
#     """Move the cursor to a specific position on the terminal."""
#     print(f"\033[{row};{col}H", end="")

# def clear_screen():
#     """Clear the entire terminal screen."""
#     print("\033[2J", end="")

# def print_at(row, col, text):
#     """Print text at a specific position on the screen."""
#     move_cursor(row, col)
#     print(text, end="")

# # Example usage
# clear_screen()

# mode = "Simple mode"
# subMode = "Resting"
# solenoidState = "on"
# def show():
#     print_at(4,1,f"Screen\t\t:{mode}{subMode}")
#     print_at(5,1,f"Encoder\t\t:{0}")
#     print_at(6,1,f"Pressure\t:{solenoidState}")
    

# if __name__ == "__main__":
#     knob = QuadratureEncoder([pin.ENC_A,pin.ENC_B])
#     button = Button(pin.ENC_BTN)
#     neopixel = NeoPixel(pin.LCD_D5,3)


#     while True:
        

#         show()
#         time.sleep(0.1)
        