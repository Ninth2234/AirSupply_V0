from pysm import State, StateMachine, Event


fsm1 = StateMachine("fsm1")
fsm2 = StateMachine("fsm2")
fsm3 = StateMachine("fsm3")

st1 = State("state1")
st2 = State("state2")


event = Event("trig")

fsm1.add_state(fsm2)
fsm1.add_state(fsm3,True)

fsm2.add_state(st1,True)
fsm2.add_state(st2)



fsm1.add_transition(fsm3,fsm2,["trig"])
fsm2.add_transition(st1,st2,["trig"])
fsm2.add_transition(st2,st1,["trig"])

fsm1.initialize()
print(fsm1,fsm1.state,fsm1.state.state)
fsm1.dispatch(event)
fsm1.dispatch(event)
print(fsm1,fsm1.state,fsm1.state.state)