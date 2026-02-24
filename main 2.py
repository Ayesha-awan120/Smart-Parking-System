import tkinter as tk
from tkinter import ttk
import threading
import time
import random
from collections import deque
from datetime import datetime

# ==========================================
# PART 1: BACKEND LOGIC (Thread Safe)
# ==========================================
class SmartParkingSystem:
    def __init__(self, total_slots):
        self.total_slots = total_slots
        # Thread Lock to prevent data corruption
        self.lock = threading.Lock() 
        self.slots_map = {i: None for i in range(1, total_slots + 1)}
        self.waiting_queue = deque()
        self.event_log = deque(maxlen=25)   
        self.history_log = deque(maxlen=25) 

    def log_event(self, type_str, detail):
        t = datetime.now().strftime("%H:%M:%S")
        with self.lock:
            self.event_log.append((t, type_str, detail))

    def log_history(self, vehicle, slot, duration, fee):
        t = datetime.now().strftime("%H:%M:%S")
        with self.lock:
            self.history_log.append((t, vehicle, f"Slot {slot}", f"{duration}s", f"${fee}"))

    def entry_request(self, vehicle_number):
        with self.lock:
            available_slot = None
            for slot_id, data in self.slots_map.items():
                if data is None:
                    available_slot = slot_id
                    break
            
            if available_slot:
                self.slots_map[available_slot] = {
                    'vehicle': vehicle_number,
                    'entry_time': datetime.now()
                }
            
        if available_slot:
            self.log_event("ENTRY", f"{vehicle_number} -> Slot {available_slot}")
        else:
            with self.lock:
                self.waiting_queue.append(vehicle_number)
            self.log_event("QUEUE", f"{vehicle_number} added to line")

    def exit_request(self, slot_id):
        # Calculate fee and duration
        with self.lock:
            if self.slots_map[slot_id] is None:
                return

            data = self.slots_map[slot_id]
            vehicle = data['vehicle']
            duration = (datetime.now() - data['entry_time']).seconds
            # Fee calculation: Base $5.00 + $0.50 per second
            fee = round(5.0 + (duration * 0.5), 2) 
            
            self.slots_map[slot_id] = None

        self.log_history(vehicle, slot_id, duration, fee)
        self.log_event("EXIT", f"{vehicle} left Slot {slot_id}")
        
        # Check Queue for priority entry
        with self.lock:
            if self.waiting_queue:
                next_vehicle = self.waiting_queue.popleft()
                self.slots_map[slot_id] = {
                    'vehicle': next_vehicle,
                    'entry_time': datetime.now()
                }
                log_prio = True
            else:
                log_prio = False

        if log_prio:
            self.log_event("PRIORITY", f"{next_vehicle} moved to Slot {slot_id}")

# ==========================================
# PART 2: SIMULATION THREAD
# ==========================================
def run_simulation(system, stop_event, pause_event):
    """Generates random car arrivals and departures."""
    car_id = 100
    while not stop_event.is_set():
        # Wait if paused
        pause_event.wait() 
        
        # Random delay between events (0.5 to 2.0 seconds)
        time.sleep(random.uniform(0.5, 2.0))
        
        if stop_event.is_set(): break
        if not pause_event.is_set(): continue

        # Randomly choose Enter (60% chance) or Leave (40% chance)
        action = random.choices(["enter", "leave"], weights=[0.6, 0.4], k=1)[0]
        
        if action == "enter":
            system.entry_request(f"CAR-{car_id}")
            car_id += 1
        elif action == "leave":
            with system.lock:
                occupied = [s for s, d in system.slots_map.items() if d is not None]
            
            if occupied:
                system.exit_request(random.choice(occupied))

# ==========================================
# PART 3: GUI (Dark Mode / Cyberpunk)
# ==========================================
class ProParkingGUI:
    def __init__(self, root, system, pause_event, stop_event):
        self.root = root
        self.system = system
        self.pause_event = pause_event
        self.stop_event = stop_event
        self.is_paused = False

        # --- THEME COLORS ---
        self.colors = {
            'bg_main':     '#0f172a',  # Dark Blue Background
            'bg_panel':    '#1e293b',  # Panel Background
            'text_light':  '#e2e8f0',  # Light Text
            'neon_cyan':   '#06b6d4',  # Cyan (Empty)
            'neon_red':    '#ef4444',  # Red (Occupied)
            'header':      '#1e1b4b',  # Header Bar
            'accent':      '#8b5cf6'   # Purple Buttons
        }

        self.root.title("🅿️ IoT PARKING MONITOR")
        self.root.geometry("1200x750")
        self.root.configure(bg=self.colors['bg_main'])
        
        self._setup_styles()
        self._build_header()
        self._build_dashboard()

        # Shutdown Handler
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
        # Start the UI Loop
        self.update_ui()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        # Treeview (Table)
        style.configure("Treeview", 
                        background=self.colors['bg_panel'],
                        foreground=self.colors['text_light'],
                        fieldbackground=self.colors['bg_panel'],
                        borderwidth=0,
                        rowheight=25)
        
        style.configure("Treeview.Heading", 
                        background="#334155", 
                        foreground="white", 
                        relief="flat",
                        font=("Segoe UI", 10, "bold"))
        
        style.map("Treeview", background=[('selected', self.colors['accent'])])
        
        # Progress Bar
        style.configure("Horizontal.TProgressbar", 
                        troughcolor=self.colors['bg_panel'], 
                        background=self.colors['neon_cyan'], 
                        thickness=10)

    def _build_header(self):
        header_frame = tk.Frame(self.root, bg=self.colors['header'], height=70, padx=20)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)
        
        tk.Label(header_frame, text="⚡ IoT PARKING MONITOR", 
                 font=("Segoe UI", 18, "bold"), 
                 bg=self.colors['header'], fg="#a5b4fc").pack(side="left", pady=15)

        self.btn_pause = tk.Button(header_frame, text="⏸ PAUSE SIMULATOR", 
                                   font=("Segoe UI", 10, "bold"),
                                   bg=self.colors['accent'], fg="white", 
                                   activebackground="#7c3aed", activeforeground="white",
                                   relief="flat", padx=15, pady=5,
                                   command=self.toggle_simulation)
        self.btn_pause.pack(side="right", pady=15)

    def _build_dashboard(self):
        main_frame = tk.Frame(self.root, bg=self.colors['bg_main'])
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # === LEFT COLUMN: SLOTS & QUEUE ===
        left_col = tk.Frame(main_frame, bg=self.colors['bg_main'])
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # 1. Queue Section
        q_frame = tk.Frame(left_col, bg=self.colors['bg_panel'], padx=15, pady=15)
        q_frame.pack(fill="x", pady=(0, 15))
        
        tk.Label(q_frame, text="Waiting Queue", font=("Segoe UI", 10), 
                 bg=self.colors['bg_panel'], fg="#94a3b8").pack(anchor="w")
        
        self.queue_bar = ttk.Progressbar(q_frame, orient="horizontal", length=100, mode="determinate", maximum=100)
        self.queue_bar.pack(fill="x", pady=5)
        
        self.lbl_queue_count = tk.Label(q_frame, text="0 Vehicles waiting", 
                                        font=("Segoe UI", 11, "bold"), 
                                        bg=self.colors['bg_panel'], fg=self.colors['neon_red'])
        self.lbl_queue_count.pack(anchor="e")

        # 2. Slots Grid
        self.slots_frame = tk.Frame(left_col, bg=self.colors['bg_main'])
        self.slots_frame.pack(fill="both", expand=True)

        self.slot_widgets = {}
        for i in range(1, self.system.total_slots + 1):
            # Outer Frame (Colored Border)
            outer = tk.Frame(self.slots_frame, bg=self.colors['neon_cyan'], padx=2, pady=2)
            outer.grid(row=(i-1)//2, column=(i-1)%2, padx=8, pady=8, sticky="nsew")

            # Inner Frame (Dark Background)
            inner = tk.Frame(outer, bg="#0f172a")
            inner.pack(fill="both", expand=True)

            # Slot Header
            header = tk.Label(inner, text=f"SLOT {i}", font=("Segoe UI", 8, "bold"), 
                              bg="#0f172a", fg="#64748b")
            header.pack(anchor="nw", padx=10, pady=5)

            # Car Icon / Text
            car_lbl = tk.Label(inner, text="EMPTY", font=("Segoe UI", 16, "bold"), 
                               bg="#0f172a", fg=self.colors['neon_cyan'])
            car_lbl.pack(expand=True)

            # Timer / Status Label
            status_lbl = tk.Label(inner, text="Available", font=("Segoe UI", 9), 
                                  bg="#0f172a", fg=self.colors['neon_cyan'])
            status_lbl.pack(anchor="se", padx=10, pady=5)

            self.slot_widgets[i] = {
                'outer': outer, 
                'inner': inner, 
                'car': car_lbl, 
                'status': status_lbl
            }

        self.slots_frame.columnconfigure(0, weight=1)
        self.slots_frame.columnconfigure(1, weight=1)
        self.slots_frame.rowconfigure(0, weight=1)
        self.slots_frame.rowconfigure(1, weight=1)
        self.slots_frame.rowconfigure(2, weight=1)

        # === RIGHT COLUMN: LOGS ===
        right_col = tk.Frame(main_frame, bg=self.colors['bg_main'], width=400)
        right_col.pack(side="right", fill="both", padx=(10, 0))

        # Table 1: Live Event Log
        self._create_table_section(right_col, "Live Event Log", 
                                   ("Time", "Type", "Details"), 
                                   [70, 60, 180], "log")

        tk.Frame(right_col, bg=self.colors['bg_main'], height=20).pack()

        # Table 2: Billing & Exit Fees
        # Corrected: Added 5 columns to match data (Time, Veh, Loc, Dur, Fee)
        self._create_table_section(right_col, "Billing & Exit Fees", 
                                   ("Time", "Veh.", "Loc", "Dur", "Fee"), 
                                   [70, 70, 60, 50, 60], "hist")

    def _create_table_section(self, parent, title, cols, widths, type_tag):
        tk.Label(parent, text=title, font=("Segoe UI", 11, "bold"), 
                 bg=self.colors['bg_main'], fg="white").pack(anchor="w", pady=(0, 5))
        
        tree = ttk.Treeview(parent, columns=cols, show="headings", height=8)
        for c, w in zip(cols, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w)
        
        tree.pack(fill="x")
        
        if type_tag == "log": self.tree_log = tree
        else: self.tree_hist = tree

    def update_ui(self):
        # Read data safely using lock
        with self.system.lock:
            slots_data = self.system.slots_map.copy()
            q_len = len(self.system.waiting_queue)
            logs = list(self.system.event_log)
            hist = list(self.system.history_log)

        current_time = datetime.now()

        # 1. Update Slots
        for i, data in slots_data.items():
            w = self.slot_widgets[i]
            if data:
                # Calculate Live Duration
                entry_time = data['entry_time']
                duration_seconds = int((current_time - entry_time).total_seconds())

                # OCCUPIED STYLE (Red Neon)
                w['outer'].config(bg=self.colors['neon_red'])
                w['car'].config(text=f"{data['vehicle']}\n🚗", fg=self.colors['neon_red'])
                w['status'].config(text=f"⏱ {duration_seconds} sec", fg=self.colors['neon_red'])
                
                # Darker red background
                w['inner'].config(bg="#2a1515") 
                w['car'].config(bg="#2a1515")
                w['status'].config(bg="#2a1515")
            else:
                # EMPTY STYLE (Cyan Neon)
                w['outer'].config(bg=self.colors['neon_cyan'])
                w['car'].config(text="EMPTY", fg=self.colors['neon_cyan'])
                w['status'].config(text="Free", fg=self.colors['neon_cyan'])
                
                # Default dark background
                w['inner'].config(bg="#0f172a")
                w['car'].config(bg="#0f172a")
                w['status'].config(bg="#0f172a")

        # 2. Update Queue
        self.lbl_queue_count.config(text=f"{q_len} Vehicles Waiting")
        self.queue_bar['value'] = min(q_len * 10, 100)

        # 3. Update Tables
        self._refresh_tree(self.tree_log, logs)
        self._refresh_tree(self.tree_hist, hist)

        # Loop every 1000ms (1 second)
        self.root.after(1000, self.update_ui)

    def _refresh_tree(self, tree, data):
        # Clear and refill table
        for i in tree.get_children(): tree.delete(i)
        for row in reversed(data): tree.insert("", "end", values=row)

    def toggle_simulation(self):
        if self.is_paused:
            self.pause_event.set()
            self.btn_pause.config(text="⏸ PAUSE SIMULATOR", bg=self.colors['accent'])
            self.is_paused = False
        else:
            self.pause_event.clear()
            self.btn_pause.config(text="▶ RESUME", bg="#059669")
            self.is_paused = True

    def on_close(self):
        """Stop threads and close window"""
        self.stop_event.set()
        self.pause_event.set()
        self.root.destroy()

# ==========================================
# EXECUTION
# ==========================================
if __name__ == "__main__":
    system = SmartParkingSystem(total_slots=6)

    stop_evt = threading.Event()
    pause_evt = threading.Event()
    pause_evt.set() # Start active

    # Launch Simulation Thread
    sim_thread = threading.Thread(target=run_simulation, args=(system, stop_evt, pause_evt))
    sim_thread.daemon = True
    sim_thread.start()

    # Launch GUI
    root = tk.Tk()
    app = ProParkingGUI(root, system, pause_evt, stop_evt)
    
    root.mainloop()