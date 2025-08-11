from threading import Thread
from queue import Queue
import platform
import os
import subprocess


class Speech_thread(Thread):

    def __init__(self, *args, **kwargs):
        super(Speech_thread, self).__init__(*args, **kwargs)
        self.queue = Queue()
        self.index = None
        self.is_broadcast = False

    def run(self):
        if self.is_broadcast:
            return

        if platform.system() == "Darwin":
            # Untuk Mac
            result = subprocess.run(['say', '-v', '?'], stdout=subprocess.PIPE)
            output = result.stdout.decode('utf-8')
            voices = []
            for line in output.splitlines():
                if line:
                    voices.append(line.split()[0])
            name = voices[self.index]
            while True:
                text = self.queue.get()
                os.system(f'say -v {name} "{text}"')
        else:
            # Untuk Linux / Raspberry Pi
            lang = "en-US"
            audio_device = "plughw:3,0"  # Ganti ini sesuai USB sound card kamu
            while True:
                text = self.queue.get()
                output_file = "output.wav"
                pico_cmd = f'pico2wave -l={lang} -w={output_file} "{text}"'
                subprocess.run(pico_cmd, shell=True)
                subprocess.run(f'aplay -D {audio_device} {output_file}', shell=True)
                os.remove(output_file)

    def put_text(self, text):
        self.queue.put(text)