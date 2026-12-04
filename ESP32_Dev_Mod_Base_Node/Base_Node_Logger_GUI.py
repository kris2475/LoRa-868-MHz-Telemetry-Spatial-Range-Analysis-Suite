from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import serial
import serial.tools.list_ports


class LoRaBaseGUI:

  def __init__(self, root):
    self.root = root
    self.root.title("LoRa Base Station Logger")
    self.root.geometry("600x450")

    self.ser = None
    self.is_running = False

    # --- UI Layout ---

    # Top Control Frame (COM Port Selection & Connect Button)
    ctrl_frame = tk.Frame(root, padx=10, pady=10)
    ctrl_frame.pack(fill=tk.X)

    tk.Label(ctrl_frame, text="COM Port:").pack(side=tk.LEFT, padx=5)

    # Dropdown for COM ports
    self.port_var = tk.StringVar()
    self.port_dropdown = ttk.Combobox(
        ctrl_frame, textvariable=self.port_var, width=15, state="readonly"
    )
    self.port_dropdown.pack(side=tk.LEFT, padx=5)
    self.populate_ports()

    # Refresh Button
    refresh_btn = tk.Button(
        ctrl_frame, text="Refresh", command=self.populate_ports
    )
    refresh_btn.pack(side=tk.LEFT, padx=5)

    # Connect / Disconnect Button
    self.connect_btn = tk.Button(
        ctrl_frame,
        text="Connect",
        command=self.toggle_connection,
        bg="green",
        fg="white",
    )
    self.connect_btn.pack(side=tk.LEFT, padx=15)

    # File Save Section Frame
    file_frame = tk.Frame(root, padx=10, pady=5)
    file_frame.pack(fill=tk.X)

    tk.Label(file_frame, text="Save File:").pack(side=tk.LEFT, padx=5)
    self.file_path_var = tk.StringVar(value="base_received_log.csv")
    self.file_entry = tk.Entry(
        file_frame, textvariable=self.file_path_var, width=35
    )
    self.file_entry.pack(side=tk.LEFT, padx=5)

    browse_btn = tk.Button(file_frame, text="Browse...", command=self.browse_file)
    browse_btn.pack(side=tk.LEFT, padx=5)

    # Console Text Display Area
    console_frame = tk.Frame(root, padx=10, pady=10)
    console_frame.pack(fill=tk.BOTH, expand=True)

    tk.Label(console_frame, text="Live Base Log Stream:").pack(
        anchor=tk.W, padx=5
    )
    self.text_area = tk.Text(console_frame, height=15, wrap=tk.WORD, bg="black", fg="lime")
    self.text_area.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

  def populate_ports(self):
    """Scans and populates available system COM ports into the dropdown."""
    ports = [port.device for port in serial.tools.list_ports.comports()]
    self.port_dropdown["values"] = ports
    if ports:
      self.port_dropdown.current(0)
    else:
      self.port_var.set("")

  def browse_file(self):
    """Opens a file dialog to choose where to save the CSV log."""
    filename = filedialog.asksaveasfilename(
        defaultextension=".csv",
        filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        initialfile="base_received_log.csv",
    )
    if filename:
      self.file_path_var.set(filename)

  def toggle_connection(self):
    """Handles opening and closing the serial connection."""
    if not self.is_running:
      port = self.port_var.get()
      if not port:
        messagebox.showerror(
            "Error", "Please select a valid COM port first."
        )
        return

      try:
        # Open serial port (115200 baud matches your base node sketch)
        self.ser = serial.Serial(port, 115200, timeout=0.1)
        self.is_running = True
        self.connect_btn.config(text="Disconnect", bg="red")
        self.port_dropdown.config(state="disabled")
        self.log_to_console(f"Connected to {port} successfully.\n")

        # Start reading serial data in the main loop
        self.root.after(100, self.read_serial)

      except Exception as e:
        messagebox.showerror("Connection Error", str(e))
    else:
      self.is_running = False
      if self.ser and self.ser.is_open:
        self.ser.close()
      self.connect_btn.config(text="Connect", bg="green")
      self.port_dropdown.config(state="readonly")
      self.log_to_console("Disconnected.\n")

  def read_serial(self):
    """Continuously reads incoming lines from the base node and logs them."""
    if self.is_running and self.ser and self.ser.is_open:
      try:
        if self.ser.in_waiting > 0:
          line = self.ser.readline().decode("utf-8", errors="ignore").strip()
          if line:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            log_line = f"[{timestamp}] {line}\n"
            self.log_to_console(log_line)

            # Save incoming lines to the specified CSV file
            with open(
                self.file_path_var.get(), mode="a", newline="", encoding="utf-8"
            ) as f:
              f.write(log_line)
      except Exception as e:
        self.log_to_console(f"[Error reading serial]: {str(e)}\n")

      # Schedule the next read check
      self.root.after(100, self.read_serial)

  def log_to_console(self, message):
    """Appends text to the GUI text box widget."""
    self.text_area.insert(tk.END, message)
    self.text_area.see(tk.END)


if __name__ == "__main__":
  root = tk.Tk()
  app = LoRaBaseGUI(root)
  root.mainloop()