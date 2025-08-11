import os
import json
import requests
from dotenv import load_dotenv
from google import genai
import random
import chess
import socket
import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import threading
import queue
import time

load_dotenv()

class LichessBot:
    def __init__(self, log_queue, lichess_token, gemini_key):
        self.log_queue = log_queue
        self.lichess_token = lichess_token
        self.gemini_key = gemini_key

        self.running = False
        self.event_thread = None
        self.game_threads = {}
        self.event_stream_response = None
        self.game_stream_responses = {}

        if self.gemini_key:
            try:
                self.client = genai.Client(api_key=self.gemini_key)
                self.log("Gemini client initialized successfully.")
            except Exception as e:
                self.log(f"[ERROR] Failed to initialize Gemini client: {e}")
        else:
            self.client = None

    def log(self, message):
        if self.log_queue:
            self.log_queue.put(message)

    def start(self):
        if not self.lichess_token or not self.gemini_key:
            self.log("[ERROR] Lichess Token or Gemini API Key is missing.")
            return
        if not self.client:
            self.log("[ERROR] Gemini client is not initialized. Cannot start.")
            return

        self.running = True
        self.event_thread = threading.Thread(target=self._run_event_stream)
        self.event_thread.daemon = True
        self.event_thread.start()
        self.log("[INFO] Bot started. Listening for Lichess events...")

    def stop(self):
        self.log("[INFO] Stopping bot...")
        self.running = False

        # Stop game threads
        for game_id in list(self.game_threads.keys()):
            if self.game_stream_responses.get(game_id):
                self.game_stream_responses[game_id].close()
            self.game_threads[game_id].join(timeout=2)
            if self.game_threads[game_id].is_alive():
                self.log(f"[WARNING] Game thread for {game_id} did not terminate gracefully.")

        # Stop event stream thread
        if self.event_stream_response:
            self.event_stream_response.close()
        if self.event_thread and self.event_thread.is_alive():
            self.event_thread.join(timeout=2)
        
        self.game_threads.clear()
        self.game_stream_responses.clear()
        self.log("[INFO] Bot stopped.")

    def _send_command_to_dobot(self, command):
        """Sends a command string to the Dobot socket server."""
        HOST = 'localhost'
        PORT = 5005
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((HOST, PORT))
                s.sendall(command.encode('utf-8'))
                self.log(f"[DOBOT] Sent command to Dobot: {command}")
        except ConnectionRefusedError:
            self.log(f"[ERROR] Connection to Dobot at {HOST}:{PORT} refused. Is the Dobot GUI running?")
        except Exception as e:
            self.log(f"[ERROR] Failed to send command to Dobot: {e}")

    def _convert_to_uci(self, move_str, board):
        move_str = move_str.strip().lower()
        if len(move_str) == 4 or len(move_str) == 5:
            return move_str
        try:
            move = board.parse_san(move_str)
            return move.uci()
        except Exception:
            return move_str
        
    def _get_gemini_move(self, fen, retries=5):
        prompt_template = (
            "Given this chess position in FEN: {fen}, suggest the best move in UCI notation "
            "(e.g., 'e2e4' or 'g8f6').{invalid_info} Respond with only the move and nothing else."
        )
        self.log(f"[DEBUG] FEN = {fen}")
        board = chess.Board(fen)

        if board.is_game_over():
            self.log("[DEBUG] Game is already over. No legal moves.")
            return None

        invalid_move = None

        for attempt in range(retries):
            try:
                invalid_info = f" Your previous move was invalid: {invalid_move}." if invalid_move else ""
                prompt = prompt_template.format(fen=fen, invalid_info=invalid_info)
                self.log(f"[DEBUG] Attempt {attempt+1}: Sending prompt to Gemini AI API")
                response = self.client.models.generate_content(model="gemini-1.5-flash", contents=prompt) # Changed model

                ai_move = response.text.strip() if hasattr(response, "text") else response.candidates[0].content.parts[0].text.strip()
                ai_move = self._convert_to_uci(ai_move, board)

                self.log(f"[DEBUG] Gemini AI Move Attempt {attempt+1}: {ai_move}")

                if ai_move in [move.uci() for move in board.legal_moves]:
                    return ai_move
                else:
                    self.log(f"[DEBUG] Invalid move from Gemini AI (Attempt {attempt+1}): {ai_move}")
                    invalid_move = ai_move

            except Exception as e:
                self.log(f"[ERROR] Error calling Gemini AI API (Attempt {attempt+1}): {e}")

        legal_moves = list(board.legal_moves)
        if legal_moves:
            fallback_move = random.choice(legal_moves).uci()
            self.log(f"[DEBUG] Returning random legal move: {fallback_move}")
            return fallback_move
        else:
            self.log("[DEBUG] No legal moves available.")
            return None

    def _send_move_to_lichess(self, game_id, move_uci):
        url = f"https://lichess.org/api/bot/game/{game_id}/move/{move_uci}"
        headers = {
            "Authorization": f"Bearer {self.lichess_token}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        try:
            response = requests.post(url, headers=headers)
            if response.status_code == 200:
                self.log(f"[MOVE] Sent move: {move_uci} to game {game_id}")
            else:
                self.log(f"[ERROR] Failed to send move to {game_id}: {response.status_code} - {response.text}")
        except Exception as e:
            self.log(f"[ERROR] Exception sending move to {game_id}: {e}")

    def _run_game_logic(self, game_id, bot_color):
        board = chess.Board()
        stream_url = f"https://lichess.org/api/bot/game/stream/{game_id}"
        headers = {"Authorization": f"Bearer {self.lichess_token}"}
        
        self.log(f"[GAME] Starting game logic for {game_id} as {bot_color}")
        
        try:
            response = requests.get(stream_url, headers=headers, stream=True)
            self.game_stream_responses[game_id] = response
            
            if response.status_code != 200:
                self.log(f"[ERROR] Game {game_id}: Failed to connect to stream: {response.status_code} - {response.text}")
                return

            self.log(f"[INFO] Game {game_id}: Successfully connected to game stream.")

            for line in response.iter_lines():
                if not self.running:
                    break
                if line:
                    try:
                        data = json.loads(line.decode("utf-8"))
                    except json.JSONDecodeError:
                        self.log(f"[WARNING] Game {game_id}: Could not parse stream line: {line}")
                        continue
                    
                    if data.get("type") == "chatLine": # Ignore chat messages
                        continue

                    moves_str = ""
                    if data.get("type") == "gameState":
                        moves_str = data["moves"]
                    elif data.get("type") == "gameFull":
                        moves_str = data["state"]["moves"]
                    
                    if not moves_str:
                        continue

                    board.reset()
                    for m in moves_str.split():
                        try:
                            board.push_uci(m)
                        except ValueError:
                            self.log(f"[WARNING] Game {game_id}: Illegal move in stream: {m}")
                    
                    is_bot_turn = board.turn == (chess.WHITE if bot_color == "white" else chess.BLACK)

                    if is_bot_turn and not board.is_game_over():
                        fen = board.fen()
                        ai_move = self._get_gemini_move(fen)
                        if ai_move:
                            move = chess.Move.from_uci(ai_move)
                            if move in board.legal_moves:
                                command_to_send = ""
                                if board.is_kingside_castling(move):
                                    command_to_send = "castle_black_kingside" if board.turn == chess.BLACK else "castle_white_kingside"
                                elif board.is_queenside_castling(move):
                                    command_to_send = "castle_black_queenside" if board.turn == chess.BLACK else "castle_white_queenside"
                                else:
                                    is_capture = board.is_capture(move)
                                    command_to_send = ai_move
                                    if is_capture:
                                        command_to_send += "c"
                                
                                if command_to_send:
                                    self._send_command_to_dobot(command_to_send)
                                
                                self._send_move_to_lichess(game_id, ai_move)
                                time.sleep(1)
                            else:
                                self.log(f"[ERROR] Game {game_id}: AI move {ai_move} not legal.")
                        else:
                            self.log(f"[ERROR] Game {game_id}: No move received from Gemini.")
            
            if board.is_game_over():
                self.log(f"[GAME] Game {game_id} is over. Reason: {board.result()}.")

        except requests.exceptions.ChunkedEncodingError:
            self.log(f"[INFO] Game {game_id}: Stream closed.")
        except Exception as e:
            self.log(f"[ERROR] Game {game_id}: Exception while streaming: {e}")
        finally:
            self.log(f"[GAME] Game logic for {game_id} finished.")
            if game_id in self.game_threads:
                del self.game_threads[game_id]
            if game_id in self.game_stream_responses:
                del self.game_stream_responses[game_id]

    def _run_event_stream(self):
        stream_url = "https://lichess.org/api/stream/event"
        headers = {"Authorization": f"Bearer {self.lichess_token}"}

        try:
            with requests.get(stream_url, headers=headers, stream=True) as r:
                self.event_stream_response = r
                for line in r.iter_lines():
                    if not self.running:
                        break
                    if line:
                        try:
                            data = json.loads(line.decode("utf-8"))
                            event_type = data.get('type')
                            self.log(f"[EVENT] Received: {event_type}")

                            if event_type == "challenge":
                                challenge_id = data["challenge"]["id"]
                                self.log(f"[CHALLENGE] Accepting challenge: {challenge_id}")
                                accept_url = f"https://lichess.org/api/challenge/{challenge_id}/accept"
                                requests.post(accept_url, headers=headers)

                            elif event_type == "gameStart":
                                game_id = data["game"]["id"]
                                if game_id not in self.game_threads:
                                    bot_color = data["game"]["color"]
                                    self.log(f"[GAME] Starting new game thread for {game_id} as {bot_color}")
                                    game_thread = threading.Thread(target=self._run_game_logic, args=(game_id, bot_color))
                                    game_thread.daemon = True
                                    self.game_threads[game_id] = game_thread
                                    game_thread.start()
                        except json.JSONDecodeError:
                            self.log(f"[WARNING] Could not parse event line: {line}")
                        except Exception as e:
                            self.log(f"[ERROR] Error processing event: {e}")
        except requests.exceptions.ConnectionError:
            self.log("[INFO] Event stream connection closed.")
        except Exception as e:
            self.log(f"[ERROR] Failed to listen to Lichess event stream: {e}")
        finally:
            self.log("[INFO] Event stream listener has stopped.")
            self.running = False


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Gemini Lichess Bot")
        self.geometry("800x600")

        self.log_queue = queue.Queue()
        self.bot = None

        self.create_widgets()
        self.process_log_queue()

    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self, padding="10")
        main_frame.grid(row=0, column=0, sticky="nsew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Config frame
        config_frame = ttk.LabelFrame(main_frame, text="Configuration", padding="10")
        config_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5)
        config_frame.grid_columnconfigure(1, weight=1)

        ttk.Label(config_frame, text="Lichess Token:").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        self.lichess_token_var = tk.StringVar(value=os.getenv("LICHESS_TOKEN", ""))
        self.lichess_entry = ttk.Entry(config_frame, textvariable=self.lichess_token_var, width=60, show="*")
        self.lichess_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=2)

        ttk.Label(config_frame, text="Gemini API Key:").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        self.gemini_key_var = tk.StringVar(value=os.getenv("GEMINI_KEY", ""))
        self.gemini_entry = ttk.Entry(config_frame, textvariable=self.gemini_key_var, width=60, show="*")
        self.gemini_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=2)

        # Control frame
        control_frame = ttk.Frame(main_frame, padding="5")
        control_frame.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.start_button = ttk.Button(control_frame, text="Start Bot", command=self.start_bot)
        self.start_button.pack(side="left", padx=5)

        self.stop_button = ttk.Button(control_frame, text="Stop Bot", command=self.stop_bot, state="disabled")
        self.stop_button.pack(side="left", padx=5)
        
        # Log frame
        log_frame = ttk.LabelFrame(main_frame, text="Logs", padding="10")
        log_frame.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=5)
        main_frame.grid_rowconfigure(2, weight=1)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, state="disabled", width=100, height=25)
        self.log_text.pack(expand=True, fill="both")

    def log(self, message):
        self.log_text.configure(state='normal')
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.configure(state='disabled')
        self.log_text.see(tk.END)

    def process_log_queue(self):
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log(message)
        except queue.Empty:
            pass
        self.after(100, self.process_log_queue)

    def start_bot(self):
        lichess_token = self.lichess_token_var.get()
        gemini_key = self.gemini_key_var.get()

        if not lichess_token or not gemini_key:
            messagebox.showerror("Error", "Lichess Token and Gemini API Key must be provided.")
            return
            
        self.bot = LichessBot(self.log_queue, lichess_token, gemini_key)
        self.bot.start()
        
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.lichess_entry.config(state="disabled")
        self.gemini_entry.config(state="disabled")

    def stop_bot(self):
        if self.bot:
            self.bot.stop()
        
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.lichess_entry.config(state="normal")
        self.gemini_entry.config(state="normal")

    def on_closing(self):
        if self.bot and self.bot.running:
            if messagebox.askyesno("Exit", "Bot is running. Do you want to stop it and exit?"):
                self.stop_bot()
                self.destroy()
        else:
            self.destroy()

if __name__ == "__main__":
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()  