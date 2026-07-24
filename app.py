import os
import sys
import json
import queue
import zipfile
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import requests

def get_base_dir():
    """Returns the base directory of the running app, whether running as source or PyInstaller .exe."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    else:
        return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = get_base_dir()
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
LLAMA_DIR = os.path.join(BASE_DIR, "llamaCPP")
MODELS_DIR = os.path.join(LLAMA_DIR, "models")
SERVER_EXE = os.path.join(LLAMA_DIR, "llama-server.exe")

GITHUB_RELEASE_URL = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"

DEFAULT_CONFIG = {
    "llm": {
        "model_path": "models/granite-4.1-3b-Q6_K.gguf",
        "port": "11434",
        "alias": "granite3b",
        "threads": "1",
        "gpu_layers": "99",
        "extra_flags": "-c 16384 -ctk q4_0 -ctv q4_0 --jinja --mmap -fa on"
    },
    "embedding": {
        "model_path": "models/granite-embedding-97M-multilingual-r2-Q6_K.gguf",
        "port": "11433",
        "alias": "embedding",
        "threads": "2",
        "gpu_layers": "0",
        "extra_flags": "--embedding -c 4192 --mmap"
    }
}

class ServerPanel(ttk.LabelFrame):
    """UI Panel managing a single llama.cpp server instance with real-time log output and health check."""
    def __init__(self, parent, title, section_key, config_data):
        super().__init__(parent, text=f" {title} ", padding=10)
        self.section_key = section_key
        self.process = None
        self.log_queue = queue.Queue()

        # Ensure model subfolder exists relative to executable
        os.makedirs(MODELS_DIR, exist_ok=True)

        # Variables
        self.var_model = tk.StringVar(value=config_data.get("model_path", ""))
        self.var_port = tk.StringVar(value=config_data.get("port", ""))
        self.var_alias = tk.StringVar(value=config_data.get("alias", ""))
        self.var_threads = tk.StringVar(value=config_data.get("threads", "2"))
        self.var_gpu_layers = tk.StringVar(value=config_data.get("gpu_layers", "0"))
        self.var_extra = tk.StringVar(value=config_data.get("extra_flags", ""))
        self.var_pid = tk.StringVar(value="PID: Off")

        self._build_ui()
        self._check_log_queue()

    def _build_ui(self):
        self.columnconfigure(1, weight=1)

        # Status Indicator & PID
        status_frame = ttk.Frame(self)
        status_frame.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 5))

        self.canvas_status = tk.Canvas(status_frame, width=16, height=16, highlightthickness=0)
        self.canvas_status.pack(side="left", padx=(0, 5))
        self.status_circle = self.canvas_status.create_oval(2, 2, 14, 14, fill="red")

        self.lbl_pid = ttk.Label(status_frame, textvariable=self.var_pid, font=("Consolas", 9, "bold"))
        self.lbl_pid.pack(side="left")

        # Controls Grid
        ttk.Label(self, text="Model (GGUF):").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_model).grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        ttk.Button(self, text="Browse...", command=self._browse_model).grid(row=1, column=2, pady=2)

        ttk.Label(self, text="Port (--port):").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_port, width=12).grid(row=2, column=1, sticky="w", padx=5, pady=2)

        ttk.Label(self, text="Alias (-a):").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_alias).grid(row=3, column=1, columnspan=2, sticky="ew", padx=5, pady=2)

        ttk.Label(self, text="CPU Threads (-t):").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_threads, width=12).grid(row=4, column=1, sticky="w", padx=5, pady=2)

        ttk.Label(self, text="GPU Layers (-ngl):").grid(row=5, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_gpu_layers, width=12).grid(row=5, column=1, sticky="w", padx=5, pady=2)

        ttk.Label(self, text="Extra Flags:").grid(row=6, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.var_extra).grid(row=6, column=1, columnspan=2, sticky="ew", padx=5, pady=2)

        # Buttons Bar
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=7, column=0, columnspan=3, pady=(8, 5), sticky="ew")

        self.btn_start = ttk.Button(btn_frame, text="Start", command=self.start_server)
        self.btn_start.pack(side="left", padx=2)

        self.btn_stop = ttk.Button(btn_frame, text="Stop", command=self.stop_server, state="disabled")
        self.btn_stop.pack(side="left", padx=2)

        self.btn_test = ttk.Button(btn_frame, text="Test Endpoint", command=self.test_server, state="disabled")
        self.btn_test.pack(side="left", padx=2)

        ttk.Button(btn_frame, text="Clear Log", command=self.clear_logs).pack(side="right", padx=2)

        # Terminal Log View
        self.txt_log = scrolledtext.ScrolledText(
            self,
            height=12,
            bg="#1E1E1E",
            fg="#D4D4D4",
            insertbackground="white",
            font=("Consolas", 8),
            wrap="word"
        )
        self.txt_log.grid(row=8, column=0, columnspan=3, sticky="nsew", pady=(5, 0))
        self.rowconfigure(8, weight=1)

    def _browse_model(self):
        initial_dir = MODELS_DIR if os.path.exists(MODELS_DIR) else BASE_DIR
        file_path = filedialog.askopenfilename(
            initialdir=initial_dir,
            title="Select GGUF Model",
            filetypes=[("GGUF Files", "*.gguf"), ("All Files", "*.*")]
        )
        if file_path:
            try:
                rel_path = os.path.relpath(file_path, LLAMA_DIR)
                self.var_model.set(rel_path)
            except ValueError:
                self.var_model.set(file_path)

    def clear_logs(self):
        self.txt_log.delete("1.0", tk.END)

    def log_message(self, message):
        self.txt_log.insert(tk.END, message)
        self.txt_log.see(tk.END)

    def _read_output(self, stream):
        for line in iter(stream.readline, ''):
            if line:
                self.log_queue.put(line)
        stream.close()

    def _check_log_queue(self):
        while not self.log_queue.empty():
            try:
                msg = self.log_queue.get_nowait()
                self.log_message(msg)
            except queue.Empty:
                break
        
        if self.process and self.process.poll() is not None:
            self.stop_server()

        self.after(100, self._check_log_queue)

    def test_server(self):
        port = self.var_port.get().strip()
        url = f"http://127.0.0.1:{port}/health"

        def worker():
            self.log_message(f"\n[TEST] Querying {url}...\n")
            try:
                resp = requests.get(url, timeout=5)
                self.log_message(f"[TEST] Status Code: {resp.status_code}\n")
                self.log_message(f"[TEST] Response: {resp.text}\n\n")
            except Exception:
                fallback_url = f"http://127.0.0.1:{port}/v1/models"
                try:
                    resp = requests.get(fallback_url, timeout=5)
                    self.log_message(f"[TEST] Status Code: {resp.status_code}\n")
                    self.log_message(f"[TEST] Response: {resp.text}\n\n")
                except Exception as ex:
                    self.log_message(f"[TEST ERROR] Failed to connect: {ex}\n\n")

        threading.Thread(target=worker, daemon=True).start()

    def get_config(self):
        return {
            "model_path": self.var_model.get().strip(),
            "port": self.var_port.get().strip(),
            "alias": self.var_alias.get().strip(),
            "threads": self.var_threads.get().strip(),
            "gpu_layers": self.var_gpu_layers.get().strip(),
            "extra_flags": self.var_extra.get().strip()
        }

    def start_server(self):
        if self.process and self.process.poll() is None:
            messagebox.showwarning("Warning", "Server is already running.")
            return

        if not os.path.exists(SERVER_EXE):
            messagebox.showerror("Error", f"Executable not found at:\n{SERVER_EXE}\n\nPlease download binaries first.")
            return

        cmd = [
            SERVER_EXE,
            "-m", self.var_model.get().strip(),
            "--port", self.var_port.get().strip(),
            "-a", self.var_alias.get().strip(),
            "-t", self.var_threads.get().strip(),
            "-ngl", self.var_gpu_layers.get().strip(),
        ]

        extra_flags = self.var_extra.get().strip()
        if extra_flags:
            cmd.extend(extra_flags.split())

        try:
            creation_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

            self.process = subprocess.Popen(
                cmd,
                cwd=LLAMA_DIR,
                creationflags=creation_flags,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )

            threading.Thread(target=self._read_output, args=(self.process.stdout,), daemon=True).start()

            self.canvas_status.itemconfig(self.status_circle, fill="#00FF00")
            self.var_pid.set(f"PID: {self.process.pid}")
            self.btn_start.config(state="disabled")
            self.btn_stop.config(state="normal")
            self.btn_test.config(state="normal")
            self.log_message(f"--- Server Started [PID: {self.process.pid}] ---\n")

        except Exception as e:
            messagebox.showerror("Execution Error", f"Failed to start process:\n{e}")

    def stop_server(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.log_message("--- Server Stopped ---\n")

        self.process = None
        self.canvas_status.itemconfig(self.status_circle, fill="red")
        self.var_pid.set("PID: Off")
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.btn_test.config(state="disabled")


class LlamaManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("llama.cpp Dual Instance Manager")
        self.geometry("1280x650")
        self.minsize(960, 550)

        # Ensure base directories exist relative to the executable path
        os.makedirs(MODELS_DIR, exist_ok=True)

        self.config_data = self.load_config()
        self._build_main_ui()

    def _build_main_ui(self):
        top_bar = ttk.Frame(self, padding=10)
        top_bar.pack(fill="x")

        ttk.Button(top_bar, text="Save Configuration", command=self.save_config).pack(side="left", padx=5)
        ttk.Button(top_bar, text="Download / Update Vulkan llama.cpp", command=self.download_vulkan_binary).pack(side="left", padx=5)

        main_container = ttk.Frame(self, padding=(10, 0, 10, 10))
        main_container.pack(fill="both", expand=True)

        main_container.columnconfigure(0, weight=1)
        main_container.columnconfigure(1, weight=1)
        main_container.rowconfigure(0, weight=1)

        self.panel_llm = ServerPanel(main_container, "LLM Server Instance", "llm", self.config_data.get("llm", {}))
        self.panel_llm.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

        self.panel_emb = ServerPanel(main_container, "Embedding Server Instance", "embedding", self.config_data.get("embedding", {}))
        self.panel_emb.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading config.json: {e}")
        return DEFAULT_CONFIG

    def save_config(self):
        config_to_save = {
            "llm": self.panel_llm.get_config(),
            "embedding": self.panel_emb.get_config()
        }
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(config_to_save, f, indent=4)
            messagebox.showinfo("Success", f"Configuration saved to:\n{CONFIG_FILE}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save configuration:\n{e}")

    def download_vulkan_binary(self):
        def worker():
            try:
                headers = {"User-Agent": "llama-manager-app"}
                resp = requests.get(GITHUB_RELEASE_URL, headers=headers, timeout=10)
                resp.raise_for_status()
                release_info = resp.json()

                target_asset = None
                for asset in release_info.get("assets", []):
                    name = asset.get("name", "").lower()
                    if "bin-win-vulkan-x64" in name and name.endswith(".zip"):
                        target_asset = asset
                        break

                if not target_asset:
                    messagebox.showerror("Error", "Could not find 'bin-win-vulkan-x64.zip' in latest GitHub release.")
                    return

                download_url = target_asset["browser_download_url"]
                zip_filename = target_asset["name"]
                zip_dest = os.path.join(BASE_DIR, zip_filename)

                os.makedirs(LLAMA_DIR, exist_ok=True)

                with requests.get(download_url, stream=True) as r:
                    r.raise_for_status()
                    with open(zip_dest, "wb") as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)

                with zipfile.ZipFile(zip_dest, "r") as zip_ref:
                    zip_ref.extractall(LLAMA_DIR)

                if os.path.exists(zip_dest):
                    os.remove(zip_dest)

                # Ensure models subfolder exists inside downloaded directory
                os.makedirs(MODELS_DIR, exist_ok=True)

                messagebox.showinfo("Success", f"Successfully extracted binaries to:\n{LLAMA_DIR}")

            except Exception as e:
                messagebox.showerror("Download Error", f"An error occurred during binary download:\n{e}")

        threading.Thread(target=worker, daemon=True).start()

    def on_close(self):
        self.panel_llm.stop_server()
        self.panel_emb.stop_server()
        self.destroy()

if __name__ == "__main__":
    app = LlamaManagerApp()
    app.mainloop()