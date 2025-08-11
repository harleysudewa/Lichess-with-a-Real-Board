import tkinter as tk
from tkinter import ttk, messagebox
from serial.tools import list_ports
import time
from lib.interface import Interface

class HomingApp:
    def __init__(self, master):
        self.master = master
        master.title("Dobot Homing Command")
        master.geometry("600x300")
        
        # Frame utama
        main_frame = ttk.Frame(master, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Port selection
        port_frame = ttk.LabelFrame(main_frame, text="Port Selection", padding="5")
        port_frame.pack(fill=tk.X, pady=5)
        
        self.port_var = tk.StringVar()
        ports = [port.device for port in list_ports.comports()]
        port_cb = ttk.Combobox(port_frame, textvariable=self.port_var, values=ports)
        port_cb.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(port_frame, text="Connect", command=self.connect_dobot).pack(side=tk.LEFT, padx=5)
        
        # Status
        self.status_var = tk.StringVar(value="Status: Not Connected")
        ttk.Label(main_frame, textvariable=self.status_var).pack(pady=10)
        
        # Homing button
        self.homing_btn = ttk.Button(main_frame, text="Start Homing", command=self.start_homing, state=tk.DISABLED)
        self.homing_btn.pack(pady=10)
        
        # Parameters display
        param_frame = ttk.LabelFrame(main_frame, text="Homing Parameters", padding="5")
        param_frame.pack(fill=tk.X, pady=5)
        
        # Parameter input fields
        input_frame = ttk.Frame(param_frame)
        input_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # x, y, z, r parameters
        params_frame = ttk.Frame(input_frame)
        params_frame.pack(fill=tk.X)
        
        self.param_vars = {
            'x': tk.DoubleVar(value=0.0),
            'y': tk.DoubleVar(value=0.0),
            'z': tk.DoubleVar(value=0.0),
            'r': tk.DoubleVar(value=0.0)
        }
        
        for i, (param, var) in enumerate(self.param_vars.items()):
            ttk.Label(params_frame, text=f"{param.upper()}:").grid(row=0, column=i*2, padx=5)
            ttk.Entry(params_frame, textvariable=var, width=8).grid(row=0, column=i*2+1, padx=5)
        
        # Set Parameters button
        ttk.Button(input_frame, text="Set Parameters", command=self.set_parameters).pack(pady=5)
        
        # Display current parameters
        self.param_text = tk.Text(param_frame, height=3, width=40)
        self.param_text.pack(padx=5, pady=5)
        
        self.bot = None
        
    def connect_dobot(self):
        if not self.port_var.get():
            messagebox.showerror("Error", "Please select a port first!")
            return
            
        try:
            self.bot = Interface(self.port_var.get())
            if self.bot.connected():
                self.status_var.set("Status: Connected")
                self.homing_btn.config(state=tk.NORMAL)
                # Get and display parameters
                params = self.bot.get_homing_paramaters()
                self.param_text.delete(1.0, tk.END)
                self.param_text.insert(tk.END, f"Parameters:\n{params}")
            else:
                self.status_var.set("Status: Connection Failed")
                messagebox.showerror("Error", "Failed to connect to Dobot")
        except Exception as e:
            self.status_var.set("Status: Connection Error")
            messagebox.showerror("Error", f"Connection error: {str(e)}")
    
    def start_homing(self):
        if not self.bot or not self.bot.connected():
            messagebox.showerror("Error", "Dobot not connected!")
            return
            
        try:
            self.status_var.set("Status: Preparing for homing...")
            self.homing_btn.config(state=tk.DISABLED)
            self.master.update()
            
            # Clear existing queue
            self.bot.stop_queue(force=True)
            self.bot.clear_queue()
            
            # Start new queue
            self.bot.start_queue()
            
            # Kirim perintah homing
            self.status_var.set("Status: Homing in progress... (check robot)")
            self.bot.set_homing_command(0, queue=False)
            time.sleep(2)
            self.status_var.set("Status: Homing command sent")
            
            self.homing_btn.config(state=tk.NORMAL)
        except Exception as e:
            self.status_var.set("Status: Homing Error")
            messagebox.showerror("Error", f"Homing error: {str(e)}")
            self.homing_btn.config(state=tk.NORMAL)
    
    def set_parameters(self):
        if not self.bot or not self.bot.connected():
            messagebox.showerror("Error", "Dobot not connected!")
            return
            
        try:
            # Get values from entry fields
            params = [self.param_vars[param].get() for param in ['x', 'y', 'z', 'r']]
            
            # Set homing parameters
            self.bot.set_homing_parameters(*params)
            
            # Get and display updated parameters
            current_params = self.bot.get_homing_paramaters()
            self.param_text.delete(1.0, tk.END)
            self.param_text.insert(tk.END, f"Current Parameters:\n{current_params}")
            
            self.status_var.set("Status: Parameters updated")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to set parameters: {str(e)}")
    
    def on_closing(self):
        if self.bot:
            try:
                self.bot._serial_port.close()
            except:
                pass
        self.master.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = HomingApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop() 