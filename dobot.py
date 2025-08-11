import tkinter as tk
from tkinter import messagebox
import serial
from serial.tools import list_ports
from pydobotplus import Dobot, CustomPosition
import time
import subprocess
import sys
import socket
import threading

# coordinate settings take the format of (x, y, z, r)
A1_SQUARE_COORDINATE = (187, -135.3, 15, 90)
# next squares x 222, 258.3, 294.8 | at D1 z is 18.3
# next squares y(start at D2) -94.6, -58.1, -19.6, 16.8
# y very end is y=132.4, z=16.5  

#y_diff = 37.95
# x_diff = 36
coordinates_kiri = {}
for rank in range(1, 9):
    for file in range(1, 5):
        key = f"{chr(64 + file)}{rank}"
        x = A1_SQUARE_COORDINATE[0] + (file - 1) * 36
        y = A1_SQUARE_COORDINATE[1] + (rank - 1) * 37.95
        z = A1_SQUARE_COORDINATE[2] + (file - 1) * 0.5
        r = A1_SQUARE_COORDINATE[3]
        coordinates_kiri[key] = (x, y, z, r)

coordinates_kiri['Home'] = (130, -200, 50, 0)
coordinates_kiri['TH'] = (201.4, -197.1, 72.2, 0)
coordinates_kiri['TA'] = (201.4, 200.3, 72.2, 0)
coordinates_kiri['Trash'] = (201.4, -197.1, 72.2, 0)
coordinates_kiri['Handover_1'] = (310, 0, 19, 0)
coordinates_kiri['Handover_2'] = (309, 75.4, 15, 0)
coordinates_kiri['Handover_3'] = (280, -50, 20, 0)

print(coordinates_kiri)

coordinates_kanan = {
    "H8": (193.1, -126.8, 26.3, 90),
    "H7": (195.9, -87.6, 26.0, 90),
    "H6": (195.9, -48.8, 25.5, 90),
    "H5": (195.9, -8.6, 25.8, 90),
    "H4": (193.5, 35.9, 25.4, 90),
    "H3": (192.7, 75.8, 26.4, 90),
    "H2": (189.1, 116.1, 27.8, 90),
    "H1": (186.3, 150.8, 29.4, 90),
    "G1": (221.6, 150.8, 31.0, 90),
    "G2": (225.2, 114.6, 30.2, 90),
    "G3": (227.3, 75.2, 28.7, 90),
    "G4": (229.8, 35.7, 29.1, 90),
    "G5": (230.4, -5.3, 27.6, 90),
    "G6": (231.0, -45.0, 28.4, 90),
    "G7": (229.9, -84.7, 28.6, 90),
    "G8": (229.9, -123.7, 30.5, 90),
    "F8": (264.3, -121.7, 33.1, 90),
    "F7": (265.5, -84.1, 32.9, 90),
    "F6": (265.5, -45.5, 31.3, 90),
    "F5": (265.5, -5.6, 31.3, 90),
    "F4": (264.6, 35.6, 31.2, 90),
    "F3": (262.7, 74.0, 32.0, 90),
    "F2": (260.1, 112.0, 32.2, 90),
    "F1": (257.6, 147.8, 33.6, 90),
    "E1": (293, 138, 38, 90),
    "E2": (294.3, 111.3, 37.0, 90),
    "E3": (296.3, 72.3, 34.9, 90),
    "E4": (298.3, 35.0, 34.8, 90),
    "E5": (299.1, -6.0, 33.4, 90),
    "E6": (299.7, -41.8, 34.1, 90),
    "E7": (298.9, -81.5, 34.9, 90),
    "E8": (294, -121, 37, 90),
    'Home': (200, -220, 60, -62.5),
    'TH': (200, -200, 70, 0),
    'TA': (200, 200, 70, 0),
    'Trash': (201.4, -197.1, 72.2, 0.8),
    'Handover_1': (320, 15, 35, 0),
    'Handover_2': (312, -62, 40, 0),
    'Handover_3': (282, -51, 20, 0),
}

class RobotPanel:
    def __init__(self, master, device, coordinates, label_text):
        self.device = device
        self.coordinates = coordinates
        self.label_text = label_text
        self.selected_position = None
        self.pick_pos = None
        self.place_pos = None
        self.capture_state = 'idle'  # idle, select_from, select_to, ready
        self.chess_capture_from = None
        self.chess_capture_to = None
        self.connected = device is not None
        self.port = None if not device else device.port if hasattr(device, 'port') else None
        self.z_safe = 80  # Default, can be set from outside

        self.frame = tk.Frame(master, bd=2, relief="groove")
        tk.Label(self.frame, text=label_text, font=("Arial", 14)).pack(pady=5)

        self.status_label = tk.Label(self.frame, text="Connected" if device else "Not Connected", fg="green" if device else "red")
        self.status_label.pack()

        self.status_output = tk.Label(self.frame, text="Status: Idle", fg="blue")
        self.status_output.pack(pady=5)

        grid_frame = tk.Frame(self.frame)
        grid_frame.pack()
        files = []
        if "Left" in self.label_text:
            files = "ABCD"
        elif "Right" in self.label_text:
            files = "EFGH"
        
        if files:
            ranks = range(8, 0, -1)  # Ranks from 8 down to 1
            tk.Label(grid_frame, text="Choose Position").grid(row=0, column=0, columnspan=len(files) + 1, pady=5)
            
            # Column headers (A, B, C, D or E, F, G, H)
            for j, file in enumerate(files):
                tk.Label(grid_frame, text=file).grid(row=1, column=j + 1)
            
            # Row headers and buttons
            for i, rank in enumerate(ranks):
                tk.Label(grid_frame, text=str(rank)).grid(row=i + 2, column=0, padx=5)
                for j, file in enumerate(files):
                    key = f"{file}{rank}"
                    if key in self.coordinates:
                        tk.Button(grid_frame, text=key, width=5,
                                  command=lambda k=key: self.select_position_capture(k)).grid(row=i + 2, column=j + 1)
        else:  # Fallback for other panels or if label doesn't match
            tk.Label(grid_frame, text="Choose Position").grid(row=0, column=0, columnspan=5)
            for i, row in enumerate("ABCDEFGH"):
                for j in range(1, 5):
                    key = f"{row}{j}"
                    tk.Button(grid_frame, text=key, width=5,
                              command=lambda k=key: self.select_position_capture(k)).grid(row=i + 1, column=j)

        special_frame = tk.Frame(self.frame)
        special_frame.pack(pady=5)
        tk.Label(special_frame, text="Special Position").grid(row=0, column=0, columnspan=2)
        tk.Button(special_frame, text="TH", width=8, command=lambda: self.select_position_capture("TH")).grid(row=1, column=0, padx=5)
        tk.Button(special_frame, text="TA", width=8, command=lambda: self.select_position_capture("TA")).grid(row=1, column=1, padx=5)

        # Tombol Connect/Disconnect
        self.btn_connect = tk.Button(self.frame, text="Disconnect" if self.connected else "Connect", width=12, command=self.toggle_connect)
        self.btn_connect.pack(pady=2)

        btn_frame = tk.Frame(self.frame)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="Set Pick", width=12, command=self.set_pick).grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="Set Place", width=12, command=self.set_place).grid(row=0, column=1, padx=5)
        tk.Button(btn_frame, text="Move Pick → Place", width=20, bg="lightgreen", command=self.pick_and_place).grid(row=1, column=0, columnspan=2, pady=5)

        # Tombol toggle gripper
        self.gripper_on = False
        self.btn_toggle_gripper = tk.Button(
            btn_frame, text="Gripper OFF", width=20, fg="black", bg="lightgray", command=self.toggle_gripper)
        self.btn_toggle_gripper.grid(row=2, column=0, columnspan=2, pady=5)

        # Tombol toggle suction
        self.suction_on = False
        self.btn_toggle_suction = tk.Button(
            btn_frame, text="Suction OFF", width=20, fg="black", bg="lightgray", command=self.toggle_suction)
        self.btn_toggle_suction.grid(row=3, column=0, columnspan=2, pady=5)

        # Tombol Get Alarm dan Clear Alarm
        tk.Button(btn_frame, text="Get Alarm", width=12, command=self.get_alarm).grid(row=4, column=0, pady=5)
        tk.Button(btn_frame, text="Clear Alarm", width=12, command=self.clear_alarm).grid(row=4, column=1, pady=5)

        # Tombol Get Position
        tk.Button(btn_frame, text="Get Current Position", width=20, bg="lightblue", command=self.get_current_position).grid(row=5, column=0, columnspan=2, pady=5)

        # Tombol Chess Capture
        self.btn_chess_capture = tk.Button(btn_frame, text="Chess Capture", width=20, bg="orange", fg="black", command=self.handle_chess_capture_click)
        self.btn_chess_capture.grid(row=6, column=0, columnspan=2, pady=5)

        tk.Button(self.frame, text="Go to HOME", width=25, command=lambda: self.move_to('Home')).pack(pady=5)

    def select_position_capture(self, pos):
        if self.capture_state == 'select_from':
            self.chess_capture_from = pos
            self.capture_state = 'select_to'
            self.status_output.config(text=f"Your Piece: {pos}. Select Target Piece.")
        elif self.capture_state == 'select_to':
            if pos == self.chess_capture_from:
                self.status_output.config(text=f"Target can't be same as source. Select Target Piece again.")
                return
            self.chess_capture_to = pos
            self.capture_state = 'ready'
            self.btn_chess_capture.config(text="Execute Capture", bg="lightgrey", fg="black")
            self.status_output.config(text=f"Target: {pos}. Press Execute Capture to confirm.")
        else:
            self.selected_position = pos
            self.status_output.config(text=f"Selected: {pos}")

    def set_pick(self):
        if self.capture_state != 'idle':
            self.handle_chess_capture_click() # Cancel capture mode
        self.pick_pos = self.selected_position
        self.status_output.config(text=f"Pick Position: {self.pick_pos}")

    def set_place(self):
        if self.capture_state != 'idle':
            self.handle_chess_capture_click() # Cancel capture mode
        self.place_pos = self.selected_position
        self.status_output.config(text=f"Place Position: {self.place_pos}")

    def move_piece(self, from_pos, to_pos):
        if not self.device:
            messagebox.showwarning("Not Connected", f"{self.label_text} is not connected.")
            return

        if from_pos not in self.coordinates or to_pos not in self.coordinates:
            messagebox.showwarning("Invalid Position", f"Position {from_pos} or {to_pos} not found for {self.label_text}")
            return
            
        root.update_idletasks()

        z_safe = self.z_safe
        x_pick, y_pick, z_pick, r_pick = self.coordinates[from_pos]
        self.device.grip(False)
        pose = self.device.get_pose().position
        self.device.move_to(x=pose.x, y=pose.y, z=pose.z + 30, r=r_pick, wait=True)
        self.device.move_to(x=x_pick, y=y_pick, z=z_safe, r=r_pick, wait=True)
        self.device.move_to(x=x_pick, y=y_pick, z=z_pick, r=r_pick, wait=True)
        self.device.grip(True)
        time.sleep(1)
        self.device.move_to(x=x_pick, y=y_pick, z=z_safe, r=r_pick, wait=True)

        if to_pos == "E1":
            x_ta, y_ta, z_ta, r_ta = self.coordinates['TA']
            # self.device.move_to(x=x_ta, y=y_ta, z=z_ta, r=r_ta, wait=True)
            z_safe = self.z_safe - 25
        elif to_pos == "E8":
            x_th, y_th, z_th, r_th = self.coordinates['TH']
            # self.device.move_to(x=x_th, y=y_th, z=z_th, r=r_th, wait=True)
            z_safe = self.z_safe - 25

        x_place, y_place, z_place, r_place = self.coordinates[to_pos]
        self.device.move_to(x=x_place, y=y_place, z=z_safe, r=r_place, wait=True)
        self.device.move_to(x=x_place, y=y_place, z=z_place, r=r_place, wait=True)
        time.sleep(1)
        self.device.grip(False)
        time.sleep(1)
        self.device.move_to(x=x_place, y=y_place, z=z_safe, r=r_place, wait=True)
        
        home_x, home_y, home_z, home_r = self.coordinates['Home']
        self.device.move_to(x=home_x, y=home_y, z=home_z, r=home_r, wait=True)
        self.status_output.config(text=f"Captured piece from {from_pos} and returned Home.", fg="black")

    def pick_and_place(self):
        if not self.pick_pos or not self.place_pos:
            messagebox.showwarning("Incomplete", "Pick and Place positions must be set.")
            return
        
        from_pos = self.pick_pos
        to_pos = self.place_pos
        
        self.status_output.config(text=f"Moving {from_pos} to {to_pos}...", fg="blue")
        self.move_piece(from_pos, to_pos)
        self.status_output.config(text=f"Moved {from_pos} to {to_pos}, returned Home.", fg="black")

    def move_to(self, label):
        if self.device and label in self.coordinates:
            x, y, z, r = self.coordinates[label]
            z_safe = self.z_safe
            self.device.move_to(x=x, y=y, z=z_safe, r=r, wait=True)
            self.device.move_to(x=x, y=y, z=z, r=r, wait=True)
            self.status_output.config(text=f"Moved to {label}")

    def close(self):
        if self.device:
            self.device.close()

    def toggle_gripper(self):
        if self.device:
            if not self.gripper_on:
                self.device.grip(True)
                self.gripper_on = True
                self.btn_toggle_gripper.config(text="Gripper ON", fg="black", bg="lightgreen")
                self.status_output.config(text="Gripper enabled", fg="green")
            else:
                self.device.grip(False)
                self.gripper_on = False
                self.btn_toggle_gripper.config(text="Gripper OFF", fg="black", bg="lightgray")
                self.status_output.config(text="Gripper disabled", fg="red")

    def toggle_suction(self):
        if self.device:
            if not self.suction_on:
                self.device.suck(True)
                self.suction_on = True
                self.btn_toggle_suction.config(text="Suction ON", fg="black", bg="lightgreen")
                self.status_output.config(text="Suction enabled", fg="green")
            else:
                self.device.suck(False)
                self.suction_on = False
                self.btn_toggle_suction.config(text="Suction OFF", fg="black", bg="lightgray")
                self.status_output.config(text="Suction disabled", fg="red")

    def toggle_connect(self):
        if self.connected:
            if self.device:
                self.device.close()
                self.device = None
            self.connected = False
            self.status_label.config(text="Not Connected", fg="red")
            self.btn_connect.config(text="Connect")
            self.status_output.config(text="Dobot disconnected", fg="red")
        else:
            # Try to reconnect to last port
            if self.port:
                try:
                    from pydobotplus import Dobot
                    self.device = Dobot(port=self.port)
                    self.device.speed(30, 30)  # Set lower speed for safer movement
                    self.connected = True
                    self.status_label.config(text="Connected", fg="green")
                    self.btn_connect.config(text="Disconnect")
                    self.status_output.config(text="Dobot connected", fg="green")
                except Exception as e:
                    self.status_output.config(text=f"Connect failed: {e}", fg="red")
            else:
                self.status_output.config(text="No port info", fg="red")

    def get_alarm(self):
        if self.device:
            try:
                alarms = self.device.get_alarms()
                self.status_output.config(text=f"Alarms: {alarms}", fg="orange")
            except Exception as e:
                self.status_output.config(text=f"Get alarm error: {e}", fg="red")
        else:
            self.status_output.config(text="Not connected", fg="red")

    def clear_alarm(self):
        if self.device:
            try:
                self.device.clear_alarms()
                self.status_output.config(text="Alarms cleared", fg="green")
            except Exception as e:
                self.status_output.config(text=f"Clear alarm error: {e}", fg="red")
        else:
            self.status_output.config(text="Not connected", fg="red")

    def get_current_position(self):
        if self.device:
            try:
                pose = self.device.get_pose().position
                pos_str = f"x:{pose.x:.1f}, y:{pose.y:.1f}, z:{pose.z:.1f}, r:{pose.r:.1f}"
                self.status_output.config(text=f"Current Pos: {pos_str}", fg="darkgreen")
            except Exception as e:
                self.status_output.config(text=f"Get position error: {e}", fg="red")
        else:
            self.status_output.config(text="Not connected", fg="red")

    def capture_piece(self, from_pos, trash_label='Trash'):
        if not self.device:
            self.status_output.config(text="Not connected", fg="red")
            return
        z_safe = self.z_safe
        xF, yF, zF, rF = self.coordinates[from_pos]
        xT, yT, zT, rT = self.coordinates[trash_label]
        # Pick
        self.device.move_to(x=xF, y=yF, z=z_safe, r=rF, wait=True)
        self.device.move_to(x=xF, y=yF, z=zF, r=rF, wait=True)
        self.device.grip(True)
        time.sleep(1)
        self.device.move_to(x=xF, y=yF, z=z_safe, r=rF, wait=True)
        # Move to trash
        self.device.move_to(x=xT, y=yT, z=z_safe, r=rT, wait=True)
        self.device.move_to(x=xT, y=yT, z=zT, r=rT, wait=True)
        self.device.grip(False)
        time.sleep(1)
        self.device.move_to(x=xT, y=yT, z=z_safe, r=rT, wait=True)
        # Return to Home
        home_x, home_y, home_z, home_r = self.coordinates['Home']
        self.device.move_to(x=home_x, y=home_y, z=home_z, r=home_r, wait=True)
        self.status_output.config(text=f"Captured piece from {from_pos}", fg="black")

    def handle_chess_capture_click(self):
        if self.capture_state == 'idle':
            # Start of capture process
            self.capture_state = 'select_from'
            self.chess_capture_from = None
            self.chess_capture_to = None
            # Disable other operations
            self.pick_pos = None
            self.place_pos = None
            self.selected_position = None
            self.status_output.config(text="Chess Capture Mode: Select your piece.")
            self.btn_chess_capture.config(text="Cancel Capture", bg="lightgrey", fg="black")
        elif self.capture_state == 'ready':
            # Execute the capture
            self.chess_capture(self.chess_capture_from, self.chess_capture_to)
            # Reset state after execution
            self.capture_state = 'idle'
            self.chess_capture_from = None
            self.chess_capture_to = None
            self.btn_chess_capture.config(text="Chess Capture", bg="orange", fg="black")
        else:  # 'select_from' or 'select_to'
            # Cancel the process
            self.capture_state = 'idle'
            self.chess_capture_from = None
            self.chess_capture_to = None
            self.status_output.config(text="Chess Capture Cancelled. Status: Idle")
            self.btn_chess_capture.config(text="Chess Capture", bg="orange", fg="black")

    def chess_capture(self, from_pos, target_pos, trash_label='Trash'):
        if not self.device:
            self.status_output.config(text="Not connected", fg="red")
            return
        z_safe = self.z_safe
        # 1. Pick lawan di target_pos, buang ke Trash
        xL, yL, zL, rL = self.coordinates[target_pos]
        xT, yT, zT, rT = self.coordinates[trash_label]
        self.device.move_to(x=xL, y=yL, z=z_safe, r=rL, wait=True)
        self.device.move_to(x=xL, y=yL, z=zL, r=rL, wait=True)
        self.device.grip(True)
        time.sleep(1)
        self.device.move_to(x=xL, y=yL, z=z_safe, r=rL, wait=True)
        self.device.move_to(x=xT, y=yT, z=z_safe, r=rT, wait=True)
        self.device.move_to(x=xT, y=yT, z=zT, r=rT, wait=True)
        self.device.grip(False)
        time.sleep(1)
        self.device.move_to(x=xT, y=yT, z=z_safe, r=rT, wait=True)
        # 2. Pick pion sendiri di from_pos, pindah ke target_pos
        xF, yF, zF, rF = self.coordinates[from_pos]
        self.device.move_to(x=xF, y=yF, z=z_safe, r=rF, wait=True)
        self.device.move_to(x=xF, y=yF, z=zF, r=rF, wait=True)
        self.device.grip(True)
        time.sleep(1)
        self.device.move_to(x=xF, y=yF, z=z_safe, r=rF, wait=True)
        self.device.move_to(x=xL, y=yL, z=z_safe, r=rL, wait=True)
        self.device.move_to(x=xL, y=yL, z=zL, r=rL, wait=True)
        self.device.grip(False)
        time.sleep(1)
        self.device.move_to(x=xL, y=yL, z=z_safe, r=rL, wait=True)
        # Kembali ke Home
        home_x, home_y, home_z, home_r = self.coordinates['Home']
        self.device.move_to(x=home_x, y=home_y, z=home_z, r=home_r, wait=True)
        self.status_output.config(text=f"Captured at {target_pos} and moved from {from_pos}", fg="black")

class DualDobotApp:
    def __init__(self, master):
        self.master = master
        master.title("Dual Dobot Pick and Place")

        # Main controls frame
        main_controls_frame = tk.Frame(master, bd=2, relief="groove")
        main_controls_frame.pack(fill="x", padx=10, pady=10)
        
        tk.Label(main_controls_frame, text="Main Controls", font=("Arial", 14, "bold")).pack()
        
        # Universal Transfer Button
        tk.Button(main_controls_frame, text="Universal Transfer / Inter-Robot Capture", width=35, bg="lightblue", fg="black",
                  command=self.open_transfer_dialog).pack(pady=5)

        # Homing Button
        tk.Button(main_controls_frame, text="Open Homing Command", width=35, bg="lightgray", fg="black",
                 command=self.open_homing).pack(pady=5)

        # Castling buttons
        castle_frame = tk.Frame(main_controls_frame)
        castle_frame.pack(pady=5)
        tk.Label(castle_frame, text="Black Player Castling:", font=("Arial", 11)).pack(side="left", padx=5)
        tk.Button(castle_frame, text="Kingside (Short)", bg="lightyellow", command=self.castle_kingside_black).pack(side="left", padx=5)
        tk.Button(castle_frame, text="Queenside (Long)", bg="lightyellow", command=self.castle_queenside_black).pack(side="left", padx=5)

        self.device_kiri = self.connect_dobot('/dev/ttyUSB0')
        self.device_kanan = self.connect_dobot('/dev/ttyUSB1')

        kiri_panel = RobotPanel(master, self.device_kiri, coordinates_kiri, "Left Dobot")
        kanan_panel = RobotPanel(master, self.device_kanan, coordinates_kanan, "Right Dobot")

        kiri_panel.port = '/dev/ttyUSB0'
        kanan_panel.port = '/dev/ttyUSB1'

        kiri_panel.z_safe = 50  # Set safe Z for left robot
        kanan_panel.z_safe = 65  # Set safe Z for right robot

        kiri_panel.frame.pack(side="left", padx=10, pady=10)
        kanan_panel.frame.pack(side="right", padx=10, pady=10)

        self.panels = [kiri_panel, kanan_panel]

        self.start_socket_server()

    def connect_dobot(self, port):
        try:
            device = Dobot(port=port)
            device.speed(30, 30)  # Set lower speed for safer movement
            return device
        except (serial.SerialException, OSError):
            messagebox.showerror("Connection Error", f"Failed to connect to Dobot on {port}.")
            return None

    def close_all(self):
        for panel in self.panels:
            panel.close()
        self.master.destroy()

    def open_homing(self):
        # Tutup koneksi ke robot dulu
        for panel in self.panels:
            if panel.device:
                panel.device.close()
                panel.device = None
                panel.status_label.config(text="Not Connected", fg="red")
                panel.btn_connect.config(text="Connect")
                panel.connected = False
        
        # Jalankan program homing
        try:
            subprocess.Popen([sys.executable, 'dobot_homing.py'])
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open homing program: {str(e)}")

    def open_transfer_dialog(self):
        dialog = tk.Toplevel(self.master)
        dialog.title("Universal Transfer")
        dialog.geometry("400x400")

        def update_pos_menu(robot_name, pos_var, pos_menu):
            menu = pos_menu["menu"]
            menu.delete(0, "end")
            coords = coordinates_kiri if robot_name == "Left" else coordinates_kanan
            # Filter out non-chess-grid positions from the dropdown
            positions = sorted([
                k for k in coords.keys()
                if 'Handover' not in k and k not in ['Home', 'TH', 'TA', 'Trash']
            ])
            for pos in positions:
                menu.add_command(label=pos, command=lambda p=pos: pos_var.set(p))
            
            if positions:
                if pos_var.get() not in positions:
                    pos_var.set(positions[0])
            else:
                pos_var.set("")

        # --- Source Robot Section ---
        tk.Label(dialog, text="Source Robot:", font=("Arial", 12)).pack(pady=(10, 2))
        src_var = tk.StringVar(value="Left")
        
        src_radio_frame = tk.Frame(dialog)
        src_radio_frame.pack()
        
        tk.Label(dialog, text="Source Position:").pack(pady=(5, 2))
        src_pos_var = tk.StringVar()
        src_pos_menu = tk.OptionMenu(dialog, src_pos_var, "")
        src_pos_menu.pack()

        def on_select_source():
            update_pos_menu(src_var.get(), src_pos_var, src_pos_menu)

        tk.Radiobutton(src_radio_frame, text="Left", variable=src_var, value="Left", command=on_select_source).pack(side="left", padx=10)
        tk.Radiobutton(src_radio_frame, text="Right", variable=src_var, value="Right", command=on_select_source).pack(side="left", padx=10)

        # --- Target Robot Section ---
        tk.Label(dialog, text="Target Robot:", font=("Arial", 12)).pack(pady=(10, 2))
        tgt_var = tk.StringVar(value="Right")

        tgt_radio_frame = tk.Frame(dialog)
        tgt_radio_frame.pack()

        tk.Label(dialog, text="Target Position:").pack(pady=(5, 2))
        tgt_pos_var = tk.StringVar()
        tgt_pos_menu = tk.OptionMenu(dialog, tgt_pos_var, "")
        tgt_pos_menu.pack()

        def on_select_target():
            update_pos_menu(tgt_var.get(), tgt_pos_var, tgt_pos_menu)

        tk.Radiobutton(tgt_radio_frame, text="Left", variable=tgt_var, value="Left", command=on_select_target).pack(side="left", padx=10)
        tk.Radiobutton(tgt_radio_frame, text="Right", variable=tgt_var, value="Right", command=on_select_target).pack(side="left", padx=10)

        on_select_source()
        on_select_target()

        # --- Handover and Transfer button ---
        tk.Label(dialog, text="Handover Point:", font=("Arial", 12)).pack(pady=(10, 2))
        handover_var = tk.StringVar(value="Handover_1")
        handover_keys = ['Handover_1', 'Handover_2', 'Handover_3']
        tk.OptionMenu(dialog, handover_var, *handover_keys).pack()

        is_capture_var = tk.BooleanVar(value=False)
        tk.Checkbutton(dialog, text="This is a capture move", variable=is_capture_var).pack(pady=10)

        def do_transfer():
            src_robot_name = src_var.get()
            tgt_robot_name = tgt_var.get()
            
            src_panel = next((p for p in self.panels if src_robot_name in p.label_text), None)
            tgt_panel = next((p for p in self.panels if tgt_robot_name in p.label_text), None)
            
            if src_panel is None or tgt_panel is None:
                 messagebox.showerror("Error", "Could not find robot panels. Make sure they are connected.")
                 return

            if src_panel == tgt_panel:
                messagebox.showerror("Error", "Source and target robot must be different!")
                return
            if not src_pos_var.get() or not tgt_pos_var.get():
                messagebox.showerror("Error", "Please select both source and target positions!")
                return
            
            # Decide which function to call
            if is_capture_var.get():
                self.inter_robot_capture(
                    src_panel, tgt_panel, 
                    src_pos_var.get(), tgt_pos_var.get(), 
                    handover_var.get()
                )
            else:
                self.transfer_between_robots(
                    src_panel, tgt_panel, 
                    src_pos_var.get(), tgt_pos_var.get(), 
                    handover_var.get()
                )
            
            dialog.destroy()

        tk.Button(dialog, text="Execute Transfer", command=do_transfer, bg="green", fg="white", font=("Arial", 12, "bold")).pack(pady=20)

    def inter_robot_capture(self, from_panel, to_panel, from_pos, to_pos, handover_label):
        """
        Executes a capture move between two robots.
        1. The target robot removes its piece from the board.
        2. A standard transfer is performed to move the source robot's piece.
        """
        if not from_panel.device or not to_panel.device:
            messagebox.showerror("Error", "Both robots must be connected!")
            return

        # Step 1: Target robot removes the piece at `to_pos`
        to_panel.status_output.config(text=f"Capture: Clearing target {to_pos}...", fg="orange")
        to_panel.capture_piece(to_pos)

        # Step 2: Perform the transfer from `from_pos` to `to_pos`
        from_panel.status_output.config(text=f"Capture: Moving {from_pos} to {to_pos}...", fg="orange")
        self.transfer_between_robots(from_panel, to_panel, from_pos, to_pos, handover_label)
        from_panel.status_output.config(text="Inter-robot capture complete.", fg="green")
        to_panel.status_output.config(text="Inter-robot capture complete.", fg="green")

    def transfer_between_robots(self, from_panel, to_panel, from_pos, to_pos, handover_label):
        if not from_panel.device or not to_panel.device:
            messagebox.showerror("Error", "Both robots must be connected!")
            return
        # Set speed slow for both robots before transfer
        from_panel.device.speed(30, 30)
        to_panel.device.speed(30, 30)

        # Get coordinates for the handover point for EACH robot
        try:
            handover_coords_from = from_panel.coordinates[handover_label]
            handover_coords_to = to_panel.coordinates[handover_label]
        except KeyError:
            messagebox.showerror("Error", f"Handover point '{handover_label}' not defined for one of the robots.")
            return

        xF, yF, zF, rF = from_panel.coordinates[from_pos]
        xH_from, yH_from, zH_from, rH_from = handover_coords_from  # From robot's handover coords
        
        xT, yT, zT, rT = to_panel.coordinates[to_pos]
        xH_to, yH_to, zH_to, rH_to = handover_coords_to  # To robot's handover coords
        
        z_safe_from = from_panel.z_safe
        z_safe_to = to_panel.z_safe
        
        # 1. Source robot pick (jump to safe height, then down)
        from_panel.device.move_to(x=xF, y=yF, z=z_safe_from, r=rF, wait=True)
        from_panel.device.move_to(x=xF, y=yF, z=zF, r=rF, wait=True)
        from_panel.device.grip(True)
        time.sleep(1)
        from_panel.device.move_to(x=xF, y=yF, z=z_safe_from, r=rF, wait=True)
        
        # 2. Source robot to ITS handover point, drop piece
        from_panel.device.move_to(x=xH_from, y=yH_from, z=z_safe_from, r=rH_from, wait=True)
        from_panel.device.move_to(x=xH_from, y=yH_from, z=zH_from, r=rH_from, wait=True)
        from_panel.device.grip(False)
        time.sleep(1)
        from_panel.device.move_to(x=xH_from, y=yH_from, z=z_safe_from, r=rH_from, wait=True)
        
        # Source robot return to Home
        home_x, home_y, home_z, home_r = from_panel.coordinates['Home']
        from_panel.device.move_to(x=home_x, y=home_y, z=home_z, r=home_r, wait=True)
        
        # 3. Target robot to ITS handover point, pick piece
        current_pose = to_panel.device.get_pose().position
        to_panel.device.move_to(x=current_pose.x, y=current_pose.y, z=current_pose.z + 40, r=rH_to, wait=True)
        to_panel.device.move_to(x=xH_to, y=yH_to, z=z_safe_to, r=rH_to, wait=True)
        to_panel.device.move_to(x=xH_to, y=yH_to, z=zH_to, r=rH_to, wait=True)
        to_panel.device.grip(True)
        time.sleep(1)
        to_panel.device.move_to(x=xH_to, y=yH_to, z=z_safe_to, r=rH_to, wait=True)
        
        # 4. Target robot to destination, place
        to_panel.device.move_to(x=xT, y=yT, z=z_safe_to, r=rT, wait=True)
        to_panel.device.move_to(x=xT, y=yT, z=zT, r=rT, wait=True)
        to_panel.device.grip(False)
        time.sleep(1)
        to_panel.device.move_to(x=xT, y=yT, z=z_safe_to, r=rT, wait=True)
        
        # Target robot return to Home
        home_x2, home_y2, home_z2, home_r2 = to_panel.coordinates['Home']
        to_panel.device.move_to(x=home_x2, y=home_y2, z=home_z2, r=home_r2, wait=True)

    def castle_kingside_black(self):
        """ Moves E8->G8 and H8->F8 using the right robot. """
        kanan_panel = next((p for p in self.panels if "Right" in p.label_text), None)
        if not (kanan_panel and kanan_panel.device):
            messagebox.showerror("Error", "Right robot is not connected.")
            return

        kanan_panel.status_output.config(text="Castling Kingside: Moving King E8->G8...", fg="blue")
        root.update_idletasks()
        kanan_panel.move_piece('E8', 'G8')
        
        kanan_panel.status_output.config(text="Castling Kingside: Moving Rook H8->F8...", fg="blue")
        root.update_idletasks()
        kanan_panel.move_piece('H8', 'F8')
        
        kanan_panel.status_output.config(text="Kingside Castle complete.", fg="green")

    def castle_queenside_black(self):
        """ Moves E8->C8 and A8->D8 using both robots. """
        kiri_panel = next((p for p in self.panels if "Left" in p.label_text), None)
        kanan_panel = next((p for p in self.panels if "Right" in p.label_text), None)

        if not (kiri_panel and kiri_panel.device and kanan_panel and kanan_panel.device):
            messagebox.showerror("Error", "Both robots must be connected for Queenside Castle.")
            return

        kanan_panel.status_output.config(text="Castling Queenside: Transfering King E8->C8...", fg="blue")
        kiri_panel.status_output.config(text="Castling Queenside: Transfering King E8->C8...", fg="blue")
        root.update_idletasks()
        self.transfer_between_robots(kanan_panel, kiri_panel, 'E8', 'C8', 'Handover_1')
        
        kiri_panel.status_output.config(text="Castling Queenside: Moving Rook A8->D8...", fg="blue")
        root.update_idletasks()
        kiri_panel.move_piece('A8', 'D8')
        
        kiri_panel.status_output.config(text="Queenside Castle complete.", fg="green")
        kanan_panel.status_output.config(text="Queenside Castle complete.", fg="green")

    def start_socket_server(self, host='localhost', port=5005):
        def server_thread():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((host, port))
            s.listen(1)
            print(f"[DOBOT] Socket server listening on {host}:{port}")
            while True:
                conn, addr = s.accept()
                with conn:
                    data = conn.recv(1024)
                    if data:
                        move_command = data.decode().strip()
                        print(f"[DOBOT] Received move command: {move_command}")
                        # Schedule the move execution on the main thread
                        self.master.after(0, self.execute_chess_move, move_command)

        threading.Thread(target=server_thread, daemon=True).start()

    def get_panel_for_square(self, square):
        """Find which robot panel a square belongs to."""
        for panel in self.panels:
            if square in panel.coordinates:
                return panel
        return None

    def execute_chess_move(self, move_command):
        """
        Parses a move command from the socket and executes the corresponding
        robot action, handling normal moves, intra-robot captures, and
        inter-robot captures/transfers.
        """
        print(f"[DOBOT] Executing command: {move_command}")

        # Handle special commands first (e.g., castling)
        if move_command == "castle_black_kingside":
            print("[DOBOT] Executing Black Kingside Castle.")
            self.castle_kingside_black()
            return
        elif move_command == "castle_black_queenside":
            print("[DOBOT] Executing Black Queenside Castle.")
            self.castle_queenside_black()
            return
        # Add handlers for white castling if implemented later
        # elif move_command == "castle_white_kingside": ...

        is_capture = move_command.endswith('c')
        move_uci = move_command.rstrip('c')

        if len(move_uci) < 4:
            print(f"[DOBOT] ERROR: Invalid move UCI '{move_uci}'")
            return

        from_sq = move_uci[:2].upper()
        to_sq = move_uci[2:4].upper()

        from_panel = self.get_panel_for_square(from_sq)
        to_panel = self.get_panel_for_square(to_sq)

        if not from_panel:
            print(f"[DOBOT] ERROR: Could not find panel for source square {from_sq}")
            return
        if not to_panel:
            print(f"[DOBOT] ERROR: Could not find panel for target square {to_sq}")
            return

        # Execute the move based on whether it's a capture and which panels are involved
        if is_capture:
            if from_panel == to_panel:
                print(f"[DOBOT] Executing intra-robot capture: {from_sq} -> {to_sq}")
                from_panel.chess_capture(from_sq, to_sq)
            else:
                print(f"[DOBOT] Executing inter-robot capture: {from_sq} -> {to_sq}")
                self.inter_robot_capture(from_panel, to_panel, from_sq, to_sq, 'Handover_1')
        else:  # Not a capture
            if from_panel == to_panel:
                print(f"[DOBOT] Executing intra-robot move: {from_sq} -> {to_sq}")
                from_panel.move_piece(from_sq, to_sq)
            else:
                print(f"[DOBOT] Executing inter-robot transfer: {from_sq} -> {to_sq}")
                self.transfer_between_robots(from_panel, to_panel, from_sq, to_sq, 'Handover_1')

if __name__ == "__main__":
    root = tk.Tk()
    root.geometry("750x1000")
    app = DualDobotApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close_all)
    root.mainloop()