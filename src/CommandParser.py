class CommandParser:
    def __init__(self):
        self.commands = {"help":{"func":self.help,"desc": "Display available commands and their descriptions"}}

    def register_command(self, command:str, func, desc=""):
        command = command.lower()
        self.commands[command] = {"func":func,"desc":desc}

    def send_response(self,msg:str):
        print(msg)
    
    def parse(self, input_command):
        cmd_line = input_command.lower().split("=")
        cmd = cmd_line[0].strip()
        args = [s.strip() for s in cmd_line[1:]]


        if cmd not in self.commands.keys():
            self.invalid_cmd(cmd)
            return False


        ## NOTE old version api
        ## check args
        # kwargs = dict()
        # for arg in args:
        #     if '=' not in arg:
        #         self._invalid_arg(arg)
        #         return False
        #     key,value = arg.split("=")
        #     kwargs[key] = value

        # self._execution(cmd, kwargs) ## old version api
        if self._execution(cmd, {"args":args}):  ## new version api"}):
            self.on_parse_success(input_command)   
            
        else:
            return

    def on_parse_success(self,input_command):
        """
        Provoke after parsing success, override this function.

        Args:
            input_command (str): The original input command string provided by the user.
        """
        self.send_response("OK")

    def _execution(self, cmd_name, args):
        try:
            func = self.commands[cmd_name]["func"]
            func(**args)
            return True
        except ValueError as e:
            self.send_response(f"Error: {e}")
            return False
            # desc=self.commands[cmd_name]["desc"]
            # self.send_response(f"{cmd_name}: {desc}")

    def invalid_cmd(self,cmd):
        self.send_response(f"Error: Command '{cmd.upper()}' not recognized")
        self.send_response("Use 'HELP' to get a list of all available commands.")

    def _invalid_arg(self,arg):
        self.send_response(f"Error: Invalid argument format '{arg}'. Expected 'key=value'.")


    def help(self,**kwargs):

        """Displays a list of all available commands and their descriptions."""
        self.send_response("\n")
        self.send_response("List of all available commands")
        for cmd, details in sorted(self.commands.items()):  # Iterate through commands
            self.send_response(f"{cmd.upper():<20} {details['desc']}")
        self.send_response("\n")
        




if __name__ == "__main__":

    def setSimpleMode(**kwargs):
        # Check if the required arguments are present
        if "P" not in kwargs or "Valve" not in kwargs:
            raise ValueError("Both 'P' (pressure) and 'Valve' must be specified")

        # Validate 'P' argument (should be a numeric value)
        pressure = kwargs["P"]
        if not isinstance(pressure, (int, float)):
            raise ValueError("'P' must be a number representing pressure")

        # Validate 'Valve' argument (should be either 'on' or 'off')
        valve_state = kwargs["Valve"]
        if valve_state not in ["on", "off"]:
            raise ValueError("'Valve' must be either 'on' or 'off'")

        # If all validations pass, proceed with the logic
        print(f"Setting SIMPLE_MODE with Pressure: {pressure}, Valve: {valve_state}")
        # Your logic to apply the pressure and valve state goes here
        return True
    
    a = CommandParser()
    a.register_command("SIMPLE_MODE",setSimpleMode,"SET AIRSUPPLY TO SIMPLE MODE")
    a.parse("HELP")
    a.parse("1")
    a.parse("SIMPLE_MODE P=100 V=on")
    a.parse("SIMPLE_MODE P=100 V=on A1")
    a.parse("SIMPLE_MODE P=100 V=on A1")
    a.parse("")

    ## SIMPLE_MODE P=100 VALVE=True
    ## PULSE_MODE P=100 F=1 VALVE=True
    ## GET_PRESSURE
    ## GET_STATUS
    ## HELP

