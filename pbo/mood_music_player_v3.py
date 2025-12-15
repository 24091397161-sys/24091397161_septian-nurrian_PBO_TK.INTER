import os
import sys
import subprocess
import urllib.parse
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# -------------------------------------------------------------
# AUTO INSTALL 
# -------------------------------------------------------------
def auto_install(package):
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", package, "--user"])
        return True
    except:
        return False

# ===========================================================================
# IMPORT
# ===========================================================================
pygame_available = False
mutagen_available = False

try:
    import pygame
    from pygame import mixer
    mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=2048)
    pygame.mixer.init()
    pygame_available = True
except:
    if auto_install("pygame"):
        try:
            import pygame
            from pygame import mixer
            mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=2048)
            pygame.mixer.init()
            pygame_available = True
        except:
            pass

try:
    import mutagen
    mutagen_available = True
except:
    if auto_install("mutagen"):
        try:
            import mutagen
            mutagen_available = True
        except:
            pass

# ===========================================================================
# AUDIO ENGINE — menggunakan get_pos() untuk waktu akurat
# ===========================================================================
class AudioEngine:
    def __init__(self):
        self._current_path = None
        self._current_duration = 0  # dalam detik
        self._is_playing = False
        self._is_paused = False
        self._paused_pos = 0  # dalam milidetik

    def load_source(self, file_path):
        if not pygame_available:
            return False
        try:
            self._current_path = file_path
            self._current_duration = 0
            if mutagen_available:
                try:
                    audio = mutagen.File(file_path)
                    if audio and hasattr(audio.info, 'length'):
                        self._current_duration = audio.info.length
                except:
                    pass
            return True
        except:
            return False

    def play_audio(self):
        if not self._current_path or not os.path.exists(self._current_path):
            return
        try:
            from pygame import mixer
            mixer.music.load(self._current_path)
            if self._is_paused:
                # Lanjut dari posisi jeda
                mixer.music.play(start=self._paused_pos / 1000.0)
            else:
                mixer.music.play()
            self._is_playing = True
            self._is_paused = False
        except:
            pass

    def pause_audio(self):
        from pygame import mixer
        mixer.music.pause()
        self._is_paused = True
        # Simpan posisi jeda (dalam milidetik)
        self._paused_pos = mixer.music.get_pos()

    def stop_audio(self):
        from pygame import mixer
        mixer.music.stop()
        self._is_playing = False
        self._is_paused = False
        self._current_path = None
        self._current_duration = 0
        self._paused_pos = 0

    def get_time(self):
        """Kembalikan waktu pemutaran saat ini dalam detik (lebih akurat)"""
        from pygame import mixer
        if not self._is_playing:
            return 0
        if self._is_paused:
            return self._paused_pos / 1000.0
        # Gunakan get_pos() langsung dari pygame
        pos_ms = mixer.music.get_pos()
        if pos_ms == -1:
            return 0
        return pos_ms / 1000.0

    def is_playing_status(self):
        from pygame import mixer
        return self._is_playing and not self._is_paused and mixer.music.get_busy()

# ===========================================================================
# LYRICS MANAGER (sama)
# ===========================================================================
class LyricsManager:
    def get_lyrics_path(self, song_path):
        return os.path.splitext(song_path)[0] + ".txt"

    def read_lyrics(self, song_path):
        path = self.get_lyrics_path(song_path)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return f.read()
            except:
                return "[Error membaca file]"
        return None

    def save_lyrics(self, song_path, text):
        path = self.get_lyrics_path(song_path)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return True
        except:
            return False

# ===========================================================================
# MOOD PLAYER APP
# ===========================================================================
class MoodPlayerApp(AudioEngine):
    def __init__(self, root):
        super().__init__()
        self.root = root
        self.root.title("Tkinter Mood Music System")
        self.root.geometry("1100x750")
        self.root.resizable(False, False)
        self.root.minsize(1100, 750)
        self.root.maxsize(1100, 750)

        self.lyrics_mgr = LyricsManager()
        self.folder_path = ""
        self.all_songs_cache = []
        self.song_list = []
        self.current_song_path = None
        self.timer_id = None

        self.mood_keywords = {
            "Semua Music": [],
            "Happy": ["happy", "joy", "fun", "upbeat", "ceria", "senang", "gembira", "dance"],
            "Sad": ["sad", "slow", "deep", "melancholy", "sedih", "galau", "tangis", "broken"],
            "Relax": ["relax", "calm", "soft", "santai", "chill", "tidur", "hujan", "piano"],
            "Energetic": ["energy", "rock", "fast", "beat", "power", "semangat", "metal", "gym"]
        }
        self.setup_ui()

    def setup_ui(self):
        self.main_frame = tk.Frame(self.root)
        self.main_frame.pack(fill='both', expand=True)

        frame_header = tk.Frame(self.main_frame, padx=10, pady=10)
        frame_header.pack(fill='x')
        tk.Button(frame_header, text="📂 Pilih Folder Musik", command=self.pilih_folder,
            bg='#4CAF50', fg='white', font=('Arial', 10, 'bold')).pack(side=tk.LEFT)
        self.lbl_status_folder = tk.Label(frame_header, text="Folder belum dipilih", font=('Arial', 9), fg='gray')
        self.lbl_status_folder.pack(side=tk.LEFT, padx=10)

        frame_search = tk.Frame(self.main_frame, padx=10)
        frame_search.pack(fill='x', pady=5)
        tk.Label(frame_search, text="Filter Mood:", font=('Arial', 10, 'bold')).pack(side=tk.LEFT)
        self.var_search = tk.StringVar(value="Semua Music")
        self.entry_search = tk.Entry(frame_search, textvariable=self.var_search, font=('Arial', 11), width=30)
        self.entry_search.pack(side=tk.LEFT, padx=5)
        self.entry_search.bind('<Return>', lambda e: self.filter_mood())
        tk.Button(frame_search, text="🔍 Terapkan", command=self.filter_mood,
            bg='#2196F3', fg='white', width=10).pack(side=tk.LEFT)

        frame_content = tk.Frame(self.main_frame, padx=10, pady=5)
        frame_content.pack(fill='both', expand=True)

        frame_left = tk.Frame(frame_content)
        frame_left.pack(side=tk.LEFT, fill='both', expand=True, padx=(0, 5))
        tk.Label(frame_left, text="Daftar Lagu", font=('Arial', 10, 'bold')).pack(anchor='w')
        self.listbox = tk.Listbox(frame_left, font=('Courier', 12), bg="#f0f0f0", height=25)
        self.listbox.pack(fill='both', expand=True)
        self.listbox.bind('<Double-Button-1>', lambda e: self.action_play())

        frame_right = tk.Frame(frame_content)
        frame_right.pack(side=tk.RIGHT, fill='both', expand=True, padx=(5, 0))
        frame_lyric_tools = tk.Frame(frame_right)
        frame_lyric_tools.pack(fill='x')
        tk.Label(frame_lyric_tools, text="Lirik lagu ", font=('Arial', 9, 'bold')).pack(side=tk.LEFT)
        tk.Button(frame_lyric_tools, text="Google", command=self.open_google_lyrics,
            bg="#FF9800", fg="white", font=("Arial", 9)).pack(side=tk.RIGHT)

        self.txt_lyrics = tk.Text(frame_right, font=('Arial', 12), bg="#fffbe0", width=40)
        self.txt_lyrics.pack(fill='both', expand=True)
        tk.Button(frame_right, text="💾 Simpan Lirik", command=self.action_save_lyrics,
            bg="#607D8B", fg="white").pack(fill='x', pady=2)

        frame_footer = tk.Frame(self.main_frame, padx=10, pady=10)
        frame_footer.pack(fill='x', side=tk.BOTTOM)

        self.progress = ttk.Progressbar(frame_footer, orient="horizontal", mode="determinate")
        self.progress.pack(fill='x', pady=5)
        self.lbl_time = tk.Label(frame_footer, text="00:00 / 00:00", font=('Arial', 10), width=20)
        self.lbl_time.pack()

        frame_btns = tk.Frame(frame_footer)
        frame_btns.pack(pady=5)
        btn_style = {'font': ('Arial', 10, 'bold'), 'width': 8}
        tk.Button(frame_btns, text="▶ Play", bg="#4CAF50", fg="white", command=self.action_play, **btn_style).grid(row=0, column=0, padx=5)
        tk.Button(frame_btns, text="⏸ Pause", bg="#FFC107", fg="black", command=self.action_pause_toggle, **btn_style).grid(row=0, column=1, padx=5)
        tk.Button(frame_btns, text="■ Stop", bg="#F44336", fg="white", command=self.stop_audio, **btn_style).grid(row=0, column=2, padx=5)

    def stop_audio(self):
        super().stop_audio()
        if self.timer_id:
            self.root.after_cancel(self.timer_id)
            self.timer_id = None
        self.lbl_time.config(text="00:00 / 0:00")
        self.progress['value'] = 0
        self.root.title("Tkinter Mood Music System")

    def pilih_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_path = folder
            self.lbl_status_folder.config(text=f"Folder: {os.path.basename(folder)}")
            self.scan_files()
            self.var_search.set("Semua Music")
            self.filter_mood()

    def scan_files(self):
        self.all_songs_cache = []
        exts = ('.mp3', '.wav', '.ogg', '.flac')
        for root, dirs, files in os.walk(self.folder_path):
            for f in files:
                if f.lower().endswith(exts):
                    self.all_songs_cache.append(os.path.join(root, f))

    def filter_mood(self):
        keyword = self.var_search.get().strip().lower()
        self.listbox.delete(0, tk.END)
        self.song_list = []

        target_keys = None
        # Ganti ini:
        if keyword in ["semua music", "all", "music"]:
            target_keys = None
        else:
            # Cek apakah keyword sesuai dengan mood yang ada
        # Tampilkan semua lagu untuk SEMUA mood (tidak disarankan, tapi bisa)
            target_keys = None  # hapus logika filter sama sekali
            
            for k, v in self.mood_keywords.items():
                if k.lower() == keyword:
                    target_keys = v
                    break
            if target_keys is None:
                target_keys = [keyword]

        for path in self.all_songs_cache:
            if target_keys is None:
                match = True
            else:
                fname = os.path.basename(path).lower()
                dname = os.path.basename(os.path.dirname(path)).lower()
                match = any(k in fname or k in dname for k in target_keys)
            if match:
                self.song_list.append(path)
                display = f"[{os.path.basename(os.path.dirname(path))}] {os.path.basename(path)}"
                self.listbox.insert(tk.END, display)

        if not self.song_list:
            self.listbox.insert(tk.END, "[Info] Tidak ada lagu ditemukan.")

    def action_play(self):
        if not pygame_available:
            messagebox.showerror("Error", "Engine Audio tidak tersedia.")
            return

        try:
            sel = self.listbox.curselection()
            if not sel: return
            txt = self.listbox.get(sel[0])
            if "[Info]" in txt: return
            path = self.song_list[sel[0]]
        except:
            return

        self.stop_audio()
        self.current_song_path = path

        lyrics = self.lyrics_mgr.read_lyrics(path)
        self.txt_lyrics.delete(1.0, tk.END)
        if lyrics:
            self.txt_lyrics.insert(tk.END, lyrics)
        else:
            self.txt_lyrics.insert(tk.END, "(Lirik kosong. Gunakan fitur Google)")

        if self.load_source(path):
            self.play_audio()
            self.update_ui_loop()
            song_name = os.path.basename(path)
            if len(song_name) > 50:
                song_name = song_name[:47] + "..."
            self.root.title(f"Memutar: {song_name}")
        else:
            messagebox.showerror("Error", "Gagal memuat file audio.")

    def action_pause_toggle(self):
        if self._is_paused:
            self.play_audio()
        else:
            self.pause_audio()

    def update_ui_loop(self):
        current = self.get_time()
        total = self._current_duration

        def fmt(s):
            if s < 0:
                s = 0
            return f"{int(s)//60:02d}:{int(s)%60:02d}"

        if total > 0:
            self.lbl_time.config(text=f"{fmt(current)} / {fmt(total)}")
            pct = min(100, (current / total) * 100)
            self.progress['value'] = pct
            if current >= total - 0.5:
                self.stop_audio()
                return
        else:
            self.lbl_time.config(text=f"{fmt(current)}")
            self.progress['value'] = 0

        self.timer_id = self.root.after(100, self.update_ui_loop)

    def action_save_lyrics(self):
        if not self.current_song_path: return
        text = self.txt_lyrics.get(1.0, tk.END).strip()
        if self.lyrics_mgr.save_lyrics(self.current_song_path, text):
            messagebox.showinfo("Sukses", "Lirik tersimpan.")
        else:
            messagebox.showerror("Error", "Gagal menyimpan.")

    def open_google_lyrics(self):
        if self.current_song_path:
            name = os.path.splitext(os.path.basename(self.current_song_path))[0]
            query = urllib.parse.quote(f"Lirik {name}")
            webbrowser.open(f"https://www.google.com/search?q={query}")

# --- MAIN ---
if __name__ == "__main__":
    root = tk.Tk()
    app = MoodPlayerApp(root)
    root.mainloop()