import tkinter as tk
from tkinter import ttk
import pandas as pd
import numpy as np
import re
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- 1. Robust Log Parsing ---
def parse_log_detailed(filepath):
    data = []
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            match = re.search(r'AUT_(-?\d+\.\d+)_(-?\d+\.\d+)_Sats(\d+)_HDOP([\d\.]+)_N(\d+)(?:,-?(\d+),(-?\d+))?', line)
            if match:
                lat, lon, sats, hdop, n_id, rssi, snr = match.groups()
                data.append({
                    'packet': int(n_id),
                    'lat': float(lat),
                    'lon': float(lon),
                    'sats': int(sats),
                    'hdop': float(hdop),
                    'rssi': -abs(int(rssi)) if rssi and rssi != 'None' else None,
                    'snr': int(snr) if snr and snr != 'None' else None
                })
    return pd.DataFrame(data).drop_duplicates(subset=['packet']).sort_values('packet').reset_index(drop=True)

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi/2)**2 + np.cos(phi1)*np.cos(phi2)*np.sin(dlambda/2)**2
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
    return R * c

# Load datasets
df_base = parse_log_detailed('base_received_log.csv')
df_roamer = parse_log_detailed('lora_gps_log.csv')

min_pkt_global = int(df_roamer['packet'].min())
max_pkt_global = int(df_roamer['packet'].max())

# --- 2. Interactive GUI Application Class ---
class LoRaAnalyzerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("LoRa Telemetry Interactive Analyzer - Final Suite")
        self.root.geometry("1350x880")

        self.is_playing = False
        self.current_anim_pkt = min_pkt_global
        self.after_id = None

        # Control Frame (Left Panel)
        control_frame = ttk.LabelFrame(root, text=" Filter, Range & Playback ")
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        # Start Packet Slider
        ttk.Label(control_frame, text="Start Packet ID:").pack(anchor='w', padx=5, pady=2)
        self.start_slider = ttk.Scale(control_frame, from_=min_pkt_global, to=max_pkt_global, orient=tk.HORIZONTAL, command=self.on_slider_change)
        self.start_slider.set(min_pkt_global)
        self.start_slider.pack(fill=tk.X, padx=5)
        self.start_label = ttk.Label(control_frame, text=f"Start: {min_pkt_global}")
        self.start_label.pack(anchor='w', padx=5, pady=2)

        # End Packet Slider
        ttk.Label(control_frame, text="End Packet ID:").pack(anchor='w', padx=5, pady=(10, 2))
        self.end_slider = ttk.Scale(control_frame, from_=min_pkt_global, to=max_pkt_global, orient=tk.HORIZONTAL, command=self.on_slider_change)
        self.end_slider.set(max_pkt_global)
        self.end_slider.pack(fill=tk.X, padx=5)
        self.end_label = ttk.Label(control_frame, text=f"End: {max_pkt_global}")
        self.end_label.pack(anchor='w', padx=5, pady=2)

        # Playback Controls Frame
        playback_frame = ttk.LabelFrame(control_frame, text=" Animation Playback ")
        playback_frame.pack(fill=tk.X, padx=5, pady=10)

        btn_row = ttk.Frame(playback_frame)
        btn_row.pack(fill=tk.X, padx=5, pady=5)

        self.play_btn = ttk.Button(btn_row, text="▶ Play", command=self.toggle_play, width=10)
        self.play_btn.pack(side=tk.LEFT, padx=2)

        self.reset_btn = ttk.Button(btn_row, text="⏹ Reset", command=self.reset_playback, width=10)
        self.reset_btn.pack(side=tk.LEFT, padx=2)

        ttk.Label(playback_frame, text="Playback Speed:").pack(anchor='w', padx=5, pady=(5, 2))
        self.speed_combo = ttk.Combobox(playback_frame, values=["0.5x (Slow)", "1x (Normal)", "2x (Fast)", "5x (Very Fast)", "10x (Turbo)"], state="readonly")
        self.speed_combo.set("2x (Fast)")
        self.speed_combo.pack(fill=tk.X, padx=5, pady=2)

        # Min Satellites Filter
        ttk.Label(control_frame, text="Min Satellites (Sats):").pack(anchor='w', padx=5, pady=(15, 2))
        self.sats_slider = ttk.Scale(control_frame, from_=0, to=10, orient=tk.HORIZONTAL, command=self.on_slider_change)
        self.sats_slider.set(0)
        self.sats_slider.pack(fill=tk.X, padx=5)
        self.sats_label = ttk.Label(control_frame, text="Current Min Sats: 0")
        self.sats_label.pack(anchor='w', padx=5, pady=2)

        # Max HDOP Filter
        ttk.Label(control_frame, text="Max HDOP Threshold:").pack(anchor='w', padx=5, pady=(10, 2))
        self.hdop_slider = ttk.Scale(control_frame, from_=1.0, to=10.0, orient=tk.HORIZONTAL, command=self.on_slider_change)
        self.hdop_slider.set(10.0)
        self.hdop_slider.pack(fill=tk.X, padx=5)
        self.hdop_label = ttk.Label(control_frame, text="Current Max HDOP: 10.0")
        self.hdop_label.pack(anchor='w', padx=5, pady=2)

        # Checkboxes for Display Options
        ttk.Separator(control_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=5, pady=15)
        
        self.show_track_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="Show Roamer Track Line", variable=self.show_track_var, command=self.update_plot).pack(anchor='w', padx=5, pady=5)

        self.show_missed_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="Show Missed Packets (Red X)", variable=self.show_missed_var, command=self.update_plot).pack(anchor='w', padx=5, pady=5)

        self.scale_weight_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="Scale Marker Size by Density", variable=self.scale_weight_var, command=self.update_plot).pack(anchor='w', padx=5, pady=5)

        self.fixed_zoom_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="Lock Map Bounds (Fixed Zoom)", variable=self.fixed_zoom_var, command=self.update_plot).pack(anchor='w', padx=5, pady=5)

        # Summary Stats Text Box
        ttk.Separator(control_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=5, pady=15)
        ttk.Label(control_frame, text="Live Mission Summary:", font=('Arial', 10, 'bold')).pack(anchor='w', padx=5)
        self.stats_text = tk.Text(control_frame, height=11, width=32, bg='#f8f9fa', font=('Consolas', 9))
        self.stats_text.pack(padx=5, pady=5)

        # Matplotlib Figure Frame (Right Panel)
        self.fig, self.ax = plt.subplots(figsize=(8, 7))
        self.canvas = FigureCanvasTkAgg(self.fig, master=root)
        self.canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Initial render
        self.update_plot()

    def on_slider_change(self, event=None):
        if not self.is_playing:
            self.current_anim_pkt = int(self.start_slider.get())
        self.update_plot()

    def toggle_play(self):
        if self.is_playing:
            self.is_playing = False
            if self.after_id:
                self.root.after_cancel(self.after_id)
            self.play_btn.config(text="▶ Play")
        else:
            self.is_playing = True
            self.play_btn.config(text="⏸ Pause")
            self.animate_loop()

    def reset_playback(self):
        self.is_playing = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
        self.play_btn.config(text="▶ Play")
        self.current_anim_pkt = int(self.start_slider.get())
        self.update_plot()

    def get_speed_params(self):
        speed_str = self.speed_combo.get()
        if "0.5x" in speed_str:
            return 1, 150
        elif "1x" in speed_str:
            return 1, 70
        elif "2x" in speed_str:
            return 2, 40
        elif "5x" in speed_str:
            return 5, 30
        elif "10x" in speed_str:
            return 10, 20
        return 1, 50

    def animate_loop(self):
        if not self.is_playing:
            return

        end_pkt = int(self.end_slider.get())
        step, delay_ms = self.get_speed_params()
        
        self.current_anim_pkt += step
        if self.current_anim_pkt > end_pkt:
            self.current_anim_pkt = end_pkt
            self.is_playing = False
            self.play_btn.config(text="▶ Play")
            self.update_plot()
            return

        self.update_plot(anim_limit_pkt=self.current_anim_pkt)
        self.after_id = self.root.after(delay_ms, self.animate_loop)

    def update_plot(self, event=None, anim_limit_pkt=None):
        start_pkt = int(self.start_slider.get())
        end_pkt = int(self.end_slider.get())
        
        if start_pkt > end_pkt:
            start_pkt, end_pkt = end_pkt, start_pkt

        current_limit = end_pkt if anim_limit_pkt is None else min(anim_limit_pkt, end_pkt)

        min_sats = int(self.sats_slider.get())
        max_hdop = float(self.hdop_slider.get())
        
        self.start_label.config(text=f"Start: {start_pkt}")
        self.end_label.config(text=f"End: {end_pkt}")
        self.sats_label.config(text=f"Current Min Sats: {min_sats}")
        self.hdop_label.config(text=f"Current Max HDOP: {max_hdop:.1f}")

        # Filter datasets
        df_base_full = df_base[(df_base['packet'] >= start_pkt) & (df_base['packet'] <= end_pkt) & 
                               (df_base['sats'] >= min_sats) & (df_base['hdop'] <= max_hdop)].copy()
        df_roamer_full = df_roamer[(df_roamer['packet'] >= start_pkt) & (df_roamer['packet'] <= end_pkt) & 
                                   (df_roamer['sats'] >= min_sats) & (df_roamer['hdop'] <= max_hdop)].copy()

        df_base_f = df_base_full[df_base_full['packet'] <= current_limit]
        df_roamer_f = df_roamer_full[df_roamer_full['packet'] <= current_limit]

        base_lat = df_base.iloc[0]['lat']
        base_lon = df_base.iloc[0]['lon']

        # Calculate Instantaneous Euclidean/Haversine distance from base and cumulative walking distance
        df_roamer_full['dist_to_base_m'] = df_roamer_full.apply(lambda r: haversine(base_lat, base_lon, r['lat'], r['lon']), axis=1)
        step_dists = [0.0]
        for i in range(1, len(df_roamer_full)):
            p1 = df_roamer_full.iloc[i-1]
            p2 = df_roamer_full.iloc[i]
            step_dists.append(haversine(p1['lat'], p1['lon'], p2['lat'], p2['lon']))
        df_roamer_full['step_dist'] = step_dists
        df_roamer_full['cumulative_walk_m'] = df_roamer_full['step_dist'].cumsum()

        # Merge for comparison
        df_compare = pd.merge(df_roamer_full, df_base_full, on='packet', how='outer', suffixes=('_roamer', '_base'))
        df_compare['status'] = df_compare['lat_base'].apply(lambda x: 'Received' if pd.notnull(x) else 'Missed')
        df_compare = df_compare.sort_values('packet').reset_index(drop=True)

        # Filter comparison subset to current animation limit for plotting
        df_compare_current = df_compare[df_compare['packet'] <= current_limit]

        # Coordinate frequency density for marker scaling
        if self.scale_weight_var.get() and not df_compare_current.empty:
            df_compare_current['lat_bin'] = df_compare_current['lat_roamer'].round(4)
            df_compare_current['lon_bin'] = df_compare_current['lon_roamer'].round(4)
            density_map = df_compare_current.groupby(['lat_bin', 'lon_bin']).size().to_dict()
            df_compare_current['density'] = df_compare_current.apply(lambda r: density_map.get((round(r['lat_roamer'], 4), round(r['lon_roamer'], 4)), 1), axis=1)
            received_sizes = 35 + (df_compare_current[df_compare_current['status'] == 'Received']['density'] * 4)
            missed_sizes = 35 + (df_compare_current[df_compare_current['status'] == 'Missed']['density'] * 4)
        else:
            received_sizes = 45
            missed_sizes = 40

        # Redraw plot
        self.ax.clear()

        if self.show_track_var.get() and not df_compare_current.empty:
            self.ax.plot(df_compare_current['lon_roamer'], df_compare_current['lat_roamer'], color='darkorange', linestyle='--', alpha=0.4, label='Roamer Track')

        received = df_compare_current[df_compare_current['status'] == 'Received'].dropna(subset=['rssi_base'])
        missed = df_compare_current[df_compare_current['status'] == 'Missed']

        if not received.empty:
            self.ax.scatter(
                received['lon_roamer'], received['lat_roamer'], 
                c=received['rssi_base'], cmap='viridis', s=received_sizes if self.scale_weight_var.get() else 45, 
                edgecolor='k', linewidth=0.5, zorder=3, label='Received (RSSI Heat)'
            )

        if self.show_missed_var.get() and not missed.empty:
            self.ax.scatter(
                missed['lon_roamer'], missed['lat_roamer'], 
                color='red', marker='x', s=missed_sizes if self.scale_weight_var.get() else 40, 
                zorder=4, label='Missed / Dropped'
            )

        self.ax.scatter([base_lon], [base_lat], color='lime', marker='*', s=250, edgecolor='black', zorder=5, label='Base Station')

        # Apply Fixed Zoom Extents if checked
        if self.fixed_zoom_var.get() and not df_roamer_full.empty:
            lon_min, lon_max = df_roamer_full['lon'].min(), df_roamer_full['lon'].max()
            lat_min, lat_max = df_roamer_full['lat'].min(), df_roamer_full['lat'].max()
            lon_pad = (lon_max - lon_min) * 0.05 if lon_max != lon_min else 0.001
            lat_pad = (lat_max - lat_min) * 0.05 if lat_max != lat_min else 0.001
            self.ax.set_xlim(lon_min - lon_pad, lon_max + lon_pad)
            self.ax.set_ylim(lat_min - lat_pad, lat_max + lat_pad)

        self.ax.set_title(f'Animated LoRa Analysis (Packets {start_pkt}–{current_limit})')
        self.ax.set_xlabel('Longitude (°)')
        self.ax.set_ylabel('Latitude (°)')
        self.ax.ticklabel_format(style='plain', useOffset=False)
        self.ax.legend(loc='upper left', fontsize=9)
        self.ax.grid(True)

        # Extract latest metrics for current animation frame
        current_row = df_roamer_full[df_roamer_full['packet'] == current_limit]
        inst_dist = current_row['dist_to_base_m'].values[0] if not current_row.empty else 0.0
        cum_walk = current_row['cumulative_walk_m'].values[0] if not current_row.empty else 0.0

        total_sent = len(df_roamer_f)
        total_received = len(df_base_f.drop_duplicates(subset=['packet']))
        total_missed = max(0, total_sent - total_received)
        delivery_rate = (total_received / total_sent) * 100 if total_sent > 0 else 0
        min_rssi = df_base_f['rssi'].min() if not df_base_f.empty else 0
        max_rssi = df_base_f['rssi'].max() if not df_base_f.empty else 0

        stats_str = (
            f"Current Frame:  {current_limit}\n"
            f"Inst. Dist Base:{inst_dist:.1f} m\n"
            f"Walked (Total): {cum_walk:.1f} m\n"
            f"Total Sent:     {total_sent}\n"
            f"Received:       {total_received}\n"
            f"Missed:         {total_missed}\n"
            f"Delivery Rate:  {delivery_rate:.1f}%\n"
            f"Best RSSI:      {max_rssi} dBm\n"
            f"Worst RSSI:     {min_rssi} dBm"
        )
        self.stats_text.delete('1.0', tk.END)
        self.stats_text.insert(tk.END, stats_str)

        self.fig.canvas.draw_idle()

if __name__ == "__main__":
    root = tk.Tk()
    app = LoRaAnalyzerApp(root)
    root.mainloop()