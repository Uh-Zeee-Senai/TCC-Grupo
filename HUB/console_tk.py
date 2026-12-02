import os
import subprocess
import sys
import threading
import codecs
from queue import Empty, Queue
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
from hub_sdk import end_session

class ConsoleApp:
    def __init__(self, root, script_path, titulo):
        self.root = root
        self.root.title(f"Terminal - {titulo}")
        self.root.geometry("850x550")
        self.root.configure(bg="#090d16")
        self.root.minsize(480, 320)
        self.fullscreen = False
        self.root.bind('<F11>', self.alternar_tela)
        self.root.bind('<Escape>', self.sair_tela_cheia)
        self.audio = None
        if os.environ.get('HUB_MUSIC_FILE'):
            try:
                import pygame
                pygame.mixer.init()
                pygame.mixer.music.load(os.environ['HUB_MUSIC_FILE'])
                pygame.mixer.music.set_volume(float(os.environ.get('HUB_MUSIC_VOLUME', '0.35')))
                pygame.mixer.music.play(-1)
                self.audio = pygame.mixer
            except (ImportError, ValueError, RuntimeError):
                pass

        # Área de texto (saída do jogo)
        self.tela = ScrolledText(
            root,
            bg="#090d16",
            fg="#4ade80",
            font=("Consolas", 12),
            insertbackground="#4ade80",
            borderwidth=0,
            padx=12,
            pady=12,
            state="disabled"
        )
        self.tela.pack(fill=tk.BOTH, expand=True)

        # Barra inferior para digitar comandos
        frame_input = tk.Frame(root, bg="#0f172a", pady=8, padx=12)
        frame_input.pack(fill=tk.X)

        lbl = tk.Label(frame_input, text=">", bg="#0f172a", fg="#38bdf8", font=("Consolas", 13, "bold"))
        lbl.pack(side=tk.LEFT, padx=(0, 8))

        self.entrada = tk.Entry(
            frame_input,
            bg="#0f172a",
            fg="#f8fafc",
            insertbackground="#f8fafc",
            font=("Consolas", 12),
            borderwidth=0
        )
        self.entrada.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entrada.focus()
        self.entrada.bind("<Return>", self.enviar_comando)

        # Inicia o jogo
        pasta_jogo = os.path.dirname(script_path)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        self.processo = subprocess.Popen(
            [sys.executable, "-u", script_path],
            cwd=pasta_jogo,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env
        )

        self.saida = Queue()
        self.root.after(30, self.atualizar_saida)
        threading.Thread(target=self.ler_saida, daemon=True).start()
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)

    def escrever(self, texto):
        self.tela.configure(state="normal")
        self.tela.insert(tk.END, texto)
        self.tela.see(tk.END)
        self.tela.configure(state="disabled")

    def ler_saida(self):
        decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
        while chunk := self.processo.stdout.buffer.read1(8192):
            self.saida.put(decoder.decode(chunk))
        self.saida.put(decoder.decode(b'', final=True) + '\n\n[Fim da execução do jogo]')
        end_session()
        self.saida.put(None)

    def atualizar_saida(self):
        partes = []
        fim = False
        try:
            for _ in range(40):
                trecho = self.saida.get_nowait()
                if trecho is None:
                    fim = True
                    break
                partes.append(trecho)
        except Empty:
            pass
        if partes:
            self.escrever(''.join(partes))
        if fim:
            self.entrada.configure(state='disabled')
            if self.audio:
                self.audio.music.stop()
        else:
            self.root.after(30, self.atualizar_saida)

    def alternar_tela(self, event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes('-fullscreen', self.fullscreen)

    def sair_tela_cheia(self, event=None):
        self.fullscreen = False
        self.root.attributes('-fullscreen', False)

    def enviar_comando(self, event=None):
        texto = self.entrada.get()
        self.entrada.delete(0, tk.END)
        self.escrever(texto + "\n")
        if self.processo.poll() is None:
            self.processo.stdin.write(texto + "\n")
            self.processo.stdin.flush()

    def fechar(self):
        if self.processo.poll() is None:
            self.processo.terminate()
        self.root.destroy()

if __name__ == "__main__":
    caminho_jogo = sys.argv[1]
    titulo_jogo = sys.argv[2] if len(sys.argv) > 2 else "Jogo"
    root = tk.Tk()
    app = ConsoleApp(root, caminho_jogo, titulo_jogo)
    root.mainloop()
