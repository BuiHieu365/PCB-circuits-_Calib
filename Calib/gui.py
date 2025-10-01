# gui.py
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg # CẦN IMPORT NÀY

# Import các module/hàm từ các file đã chia
from utils import get_com_ports, get_gpib_resources, save_setup, load_setup, sendcmd_check, reload_devices
from data_handling import (
    clear_data_and_plots,
    update_plot_Vset,        
    update_plot_bat_dmm,      
    update_plot_meas_after_cal,
    update_plot_meas_onepoint  
) 
from measurement import (
    measurement_thread_cal, measurement_thread_after_cal, 
    measurement_thread_onepoint, calib_send
)

class MeasurementApp:
    def __init__(self, root, fig, ax): # CHỈ NHẬN root, fig, ax
        self.root = root
        self.fig = fig
        self.ax = ax
        self.canvas = None # Sẽ được tạo sau khi left_frame được định nghĩa
        
        # --- 1. Biến trạng thái và Dữ liệu ---
        self.is_paused = threading.Event()
        self.stop_flag = threading.Event()
        self.is_paused.set() # Bắt đầu ở trạng thái sẵn sàng chạy

        self.voltages = []
        self.bat_values = []
        self.dmm_values = []
        self.data_records = []
        self.a = 0
        self.b = 0
        
        # --- 2. Biến Tkinter (Variables) ---
        self.pow_com_var = tk.StringVar()
        self.Baud_pow_com_var = tk.StringVar(value="9600")
        self.bat_com_var = tk.StringVar()
        self.Baud_bat_com_var = tk.StringVar(value="9600")
        self.gpib_var = tk.StringVar()
        self.tenfile = tk.StringVar(value="Test_Data")
        self.CH1 = tk.IntVar()
        self.CH2 = tk.IntVar()
        self.OF2 = tk.IntVar()
        self.KD_var = tk.StringVar(value="1")
        self.stepmin_var = tk.StringVar(value="0.0")
        self.stepmax_var = tk.StringVar(value="5.0")
        self.step_var = tk.StringVar(value="0.01")
        self.stepmin_var1 = tk.StringVar(value="0.0")
        self.stepmax_var1 = tk.StringVar(value="5.0")
        self.cmd_var1 = tk.StringVar()

        # --- 3. Lưu trữ các biến/hàm quan trọng để truyền vào luồng đo ---
        self.app_state = {
            'root': self.root,
            'device_vars': {
                'pow_com_var': self.pow_com_var, 'Baud_pow_com_var': self.Baud_pow_com_var,
                'bat_com_var': self.bat_com_var, 'Baud_bat_com_var': self.Baud_bat_com_var,
                'gpib_var': self.gpib_var, 'tenfile': self.tenfile, 'CH1': self.CH1, 'CH2': self.CH2,
                'OF2': self.OF2, 'KD_var': self.KD_var, 'stepmin_var1': self.stepmin_var1,
                'stepmax_var1': self.stepmax_var1,
            },
            'data_vars': {
                'is_paused': self.is_paused, 'stop_flag': self.stop_flag,
                'voltages': self.voltages, 'bat_values': self.bat_values,
                'dmm_values': self.dmm_values, 'data_records': self.data_records,
                'a': self.a, 'b': self.b
            },
            'gui_funcs': {'button_NORMAL': self.button_NORMAL}, 
            'gui_vars': {}, 
            'plot_vars': {'ax': self.ax, 'canvas': self.canvas},
        }
        
        self.create_widgets()
        self.button_NORMAL() # Khởi tạo trạng thái nút

    def create_widgets(self):
        # Thiết lập layout chính
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = int(screen_width)
        window_height = int(screen_height)
        self.root.geometry(f"{window_width}x{window_height}")
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=2)
        self.root.grid_columnconfigure(1, weight=1)

        # Tạo Frames
        self.right_frame = tk.Frame(self.root)
        self.right_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")

        self.left_frame = tk.Frame(self.root)
        self.left_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")

        # Khung bên phải - Controls
        
        # COM/Baudrate NGUỒN
        tk.Label(self.right_frame, text="COM MÁY NGUỒN:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        self.pow_com_combobox = ttk.Combobox(self.right_frame, textvariable=self.pow_com_var, values=get_com_ports(), state="readonly")
        self.pow_com_combobox.grid(row=0, column=1, padx=20, pady=0, sticky="ew")

        tk.Label(self.right_frame, text="Baudrate COM NGUỒN:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.Baud_pow_com_combobox = ttk.Combobox(self.right_frame, textvariable=self.Baud_pow_com_var, values=["9600", "115200"])
        self.Baud_pow_com_combobox.grid(row=1, column=1, padx=20, pady=0, sticky="ew")

        # COM/Baudrate DMM
        tk.Label(self.right_frame, text="Chọn cổng COM DMM:").grid(row=2, column=0, padx=10, pady=5, sticky="w")
        self.bat_com_combobox = ttk.Combobox(self.right_frame, textvariable=self.bat_com_var, values=get_com_ports(), state="readonly")
        self.bat_com_combobox.grid(row=2, column=1, padx=20, pady=0, sticky="ew")

        tk.Label(self.right_frame, text="Chọn Baudrate COM DMM:").grid(row=3, column=0, padx=10, pady=5, sticky="w")
        self.Baud_bat_com_combobox = ttk.Combobox(self.right_frame, textvariable=self.Baud_bat_com_var, values=["9600", "115200"])
        self.Baud_bat_com_combobox.grid(row=3, column=1, padx=20, pady=0, sticky="ew")

        # GPIB & File
        tk.Label(self.right_frame, text="Nhập địa chỉ GPIB:").grid(row=4, column=0, padx=10, pady=10, sticky="w")
        self.gpib_combobox = ttk.Combobox(self.right_frame, textvariable=self.gpib_var, values=get_gpib_resources(), state="readonly")
        self.gpib_combobox.grid(row=4, column=1, padx=20, pady=0, sticky="ew")

        tk.Label(self.right_frame, text="Tên File:").grid(row=5, column=0, padx=10, pady=10, sticky="w")
        self.tenfile_combobox = ttk.Entry(self.right_frame, textvariable=self.tenfile)
        self.tenfile_combobox.grid(row=5, column=1, padx=20, pady=0, sticky="ew")

        # Kênh đo và Khuếch đại
        self.checkCH1 = tk.Checkbutton(self.right_frame, text="BAT", variable=self.CH1, command=self.handle_channel_selection1)
        self.checkCH1.grid(row=6, column=0, padx=5, pady=5)
        self.checkCH2 = tk.Checkbutton(self.right_frame, text="PSU", variable=self.CH2, command=self.handle_channel_selection2)
        self.checkCH2.grid(row=6, column=1, padx=5, pady=5)
        tk.Checkbutton(self.right_frame, text="ON/OFF RELAY CH2", variable=self.OF2).grid(row=6, column=2, padx=5, pady=5)

        tk.Label(self.right_frame, text="Chọn hệ số khuếch đại:").grid(row=7, column=0, padx=10, pady=5, sticky="w")
        self.KD_combobox = ttk.Combobox(self.right_frame, textvariable=self.KD_var, values=["1", "10", "100", "1000"], state="readonly")
        self.KD_combobox.grid(row=7, column=1, padx=20, pady=0, sticky="ew")

        # Setup nguồn
        tk.Label(self.right_frame, text="Chọn setup nguồn:").grid(row=8, column=0, padx=10, pady=5, sticky="w")
        tk.Label(self.right_frame, text="Từ:").grid(row=9, column=0, padx=10, pady=5, sticky="w")
        self.stepmin_combobox = ttk.Entry(self.right_frame, textvariable=self.stepmin_var)
        self.stepmin_combobox.grid(row=9, column=1, padx=20, pady=0, sticky="ew")

        tk.Label(self.right_frame, text="Đến:").grid(row=10, column=0, padx=10, pady=5, sticky="w")
        self.stepmax_combobox = ttk.Entry(self.right_frame, textvariable=self.stepmax_var)
        self.stepmax_combobox.grid(row=10, column=1, padx=20, pady=0, sticky="ew")

        tk.Label(self.right_frame, text="Bước đo:").grid(row=11, column=0, padx=10, pady=5, sticky="w")
        self.step_combobox = ttk.Entry(self.right_frame, textvariable=self.step_var)
        self.step_combobox.grid(row=11, column=1, padx=20, pady=0, sticky="ew")

        # Khoảng đo Cal
        tk.Label(self.right_frame, text="Khoảng đo Cal:").grid(row=12, column=0, padx=10, pady=5, sticky="w")
        tk.Label(self.right_frame, text="Từ:").grid(row=13, column=0, padx=10, pady=5, sticky="w")
        ttk.Entry(self.right_frame, textvariable=self.stepmin_var1).grid(row=13, column=1, padx=20, pady=0, sticky="ew")
        tk.Label(self.right_frame, text="Đến:").grid(row=14, column=0, padx=10, pady=5, sticky="w")
        ttk.Entry(self.right_frame, textvariable=self.stepmax_var1).grid(row=14, column=1, padx=20, pady=0, sticky="ew")

        # Command kiểm tra
        tk.Label(self.right_frame, text="Command").grid(row=15, column=0, padx=10, pady=5, sticky="w")
        ttk.Entry(self.right_frame, textvariable=self.cmd_var1).grid(row=15, column=1, padx=20, pady=0, sticky="ew")
        self.cmd_button = tk.Button(self.right_frame, text="Gửi command", command=self.sendcmd_check_wrapper)
        self.cmd_button.grid(row=15, column=2, padx=20, pady=10, sticky="ew")

        # Các nút chức năng
        self.start_button = tk.Button(self.right_frame, text="Đo trước Hiệu chuẩn", command=self.start_measurement_cal)
        self.start_button.grid(row=16, column=0, padx=20, pady=10, sticky="ew")
        self.cal_button = tk.Button(self.right_frame, text="Gửi hiệu chuẩn", command=self.calib_send_wrapper)
        self.cal_button.grid(row=16, column=1, padx=20, pady=10, sticky="ew")
        self.magain_button = tk.Button(self.right_frame, text="Đo ngẫu nhiên", command=self.start_meas_onepoint)
        self.magain_button.grid(row=17, column=0, padx=20, pady=10, sticky="ew")
        self.mbcal_button = tk.Button(self.right_frame, text="Đo sau hiệu chuẩn", command=self.start_meas_after_cal)
        self.mbcal_button.grid(row=17, column=1, padx=20, pady=10, sticky="ew")
        
        # Output Logs
        self.result_text = tk.Text(self.right_frame, height=10, width=10)
        self.result_text.grid(row=18, column=0, padx=0, pady=10, sticky="ew")
        self.result_check = tk.Text(self.right_frame, height=10, width=10)
        self.result_check.grid(row=18, column=1, padx=5, pady=10, sticky="ew")
        
        # Nút điều khiển luồng
        self.pause_button = tk.Button(self.right_frame, text="Tạm dừng", command=self.pause_measurement)
        self.pause_button.grid(row=19, column=0, padx=5, pady=10, sticky="ew")
        self.continue_button = tk.Button(self.right_frame, text="Tiếp tục", command=self.continue_measurement)
        self.continue_button.grid(row=19, column=1, padx=5, pady=10, sticky="ew")
        self.stop_button = tk.Button(self.right_frame, text="Dừng Hẳn", command=self.stop_measurement)
        self.stop_button.grid(row=19, column=2, padx=5, pady=10, sticky="ew")

        # Nút tiện ích
        tk.Button(self.right_frame, text="Clear", command=self.clear_data).grid(row=20, column=0, padx=20, pady=10, sticky="ew")
        tk.Button(self.right_frame, text="Lưu Cấu Hình", command=self.save_setup_wrapper).grid(row=20, column=1, padx=20, pady=10, sticky="ew")
        tk.Button(self.right_frame, text="Tải Cấu Hình", command=self.load_setup_wrapper).grid(row=20, column=2, padx=20, pady=10, sticky="ew")
        tk.Button(self.right_frame, text="Tải lại thiết bị", command=self.reload_devices_wrapper).grid(row=2, column=2, padx=20, pady=10, sticky="ew")

        # Khung bên trái - Đồ thị: TẠO VÀ ĐÓNG GÓI CANVAS VỚI GRID
        
        # TẠO CANVAS với self.left_frame là master
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.left_frame)
        self.app_state['plot_vars']['canvas'] = self.canvas # Cập nhật canvas vào app_state
        
        # Sử dụng grid để sắp xếp canvas bên trong left_frame
        self.canvas.get_tk_widget().grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        
        # Đảm bảo left_frame mở rộng khi cửa sổ thay đổi kích thước
        self.left_frame.grid_rowconfigure(0, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)

        # Cập nhật GUI vars cho app_state
        self.app_state['gui_vars'].update({
            'start_button': self.start_button, 'cal_button': self.cal_button, 'mbcal_button': self.mbcal_button, 
            'magain_button': self.magain_button, 'pause_button': self.pause_button, 'continue_button': self.continue_button, 
            'stop_button': self.stop_button, 'result_text': self.result_text, 'result_check': self.result_check,
            'step_combobox': self.step_combobox, 'stepmax_combobox': self.stepmax_combobox, 'stepmin_combobox': self.stepmin_combobox,
            'KD_combobox': self.KD_combobox, 'tenfile_combobox': self.tenfile_combobox, 'gpib_combobox': self.gpib_combobox,
            'Baud_bat_com_combobox': self.Baud_bat_com_combobox, 'bat_com_combobox': self.bat_com_combobox, 
            'pow_com_combobox': self.pow_com_combobox, 'Baud_pow_com_combobox': self.Baud_pow_com_combobox
        })

    # --- Phương thức điều khiển luồng và trạng thái nút ---
    
    def pause_measurement(self):
        self.is_paused.clear()
        self.pause_button.config(text="Đang tạm dừng", state=tk.DISABLED)
        self.continue_button.config(state=tk.NORMAL)

    def continue_measurement(self):
        self.is_paused.set()
        self.pause_button.config(text="Tạm dừng", state=tk.NORMAL)
        self.continue_button.config(state=tk.DISABLED)

    def stop_measurement(self):
        self.stop_flag.set()
        self.is_paused.set() 
        messagebox.showinfo("Thông báo", "Yêu cầu dừng đã được gửi. Quá trình sẽ kết thúc sau khi hoàn thành điểm đo hiện tại.")

    def button_DISABLED(self):
        widgets = [
            self.start_button, self.cal_button, self.mbcal_button, self.magain_button,
            self.step_combobox, self.stepmax_combobox, self.stepmin_combobox, self.KD_combobox,
            self.tenfile_combobox, self.gpib_combobox, self.Baud_bat_com_combobox, 
            self.bat_com_combobox, self.pow_com_combobox, self.Baud_pow_com_combobox
        ]
        for widget in widgets:
            widget.config(state=tk.DISABLED)
            
        self.pause_button.config(state=tk.NORMAL, text="Tạm dừng")
        self.continue_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)

    def button_NORMAL(self):
        widgets = [
            self.start_button, self.cal_button, self.mbcal_button, self.magain_button,
            self.step_combobox, self.stepmax_combobox, self.stepmin_combobox, self.KD_combobox,
            self.tenfile_combobox, self.gpib_combobox, self.Baud_bat_com_combobox, 
            self.bat_com_combobox, self.pow_com_combobox, self.Baud_pow_com_combobox
        ]
        for widget in widgets:
            widget.config(state=tk.NORMAL)

        self.start_button.config(text="Đo trước Hiệu chuẩn")
        self.cal_button.config(text="Gửi hiệu chuẩn")
        self.mbcal_button.config(text="Đo sau hiệu chuẩn")
        self.magain_button.config(text="Đo ngẫu nhiên")

        self.pause_button.config(state=tk.DISABLED)
        self.continue_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.DISABLED)

    # --- Phương thức xử lý sự kiện GUI ---

    def handle_channel_selection1(self):
        if self.CH1.get() == 1 and self.CH2.get() == 1:
            self.CH2.set(0)
    
    def handle_channel_selection2(self):
        if self.CH1.get() == 1 and self.CH2.get() == 1:
            self.CH1.set(0)

    # --- Phương thức khởi chạy đo lường (Wrapper) ---
    
    def validate_and_prep_measurement(self):
        """Kiểm tra input và chuẩn bị biến đo lường"""
        if not (self.CH1.get() or self.CH2.get()):
            messagebox.showinfo("Lỗi", "Vui lòng chọn một kênh đo.")
            return None
        
        try:
            # Lấy giá trị Min/Max/Step cho quá trình đo (cal, after_cal, random)
            maxstep = round(float(self.stepmax_var.get()), 3) if self.stepmax_var.get().replace(".", "", 1).isdigit() else 5
            minstep = round(float(self.stepmin_var.get()), 3) if self.stepmin_var.get().replace(".", "", 1).isdigit() else 0
            step_val = round(float(self.step_var.get()), 3) if self.step_var.get().replace(".", "", 1).isdigit() and float(self.step_var.get()) > 0 else 0.001
        except ValueError:
            messagebox.showwarning("Cảnh báo", "Giá trị bước đo không hợp lệ.")
            return None

        if not (self.pow_com_var.get() and self.bat_com_var.get() and self.gpib_var.get()):
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn cổng COM và nhập địa chỉ GPIB.")
            return None
            
        self.app_state['measurement_vars'] = {
            'minstep': minstep, 'maxstep': maxstep, 'step_val': step_val
        }
        
        return self.app_state

    def start_measurement_cal(self):
        self.clear_data()
        app_state = self.validate_and_prep_measurement()
        if not app_state:
            self.button_NORMAL()
            return
            
        self.button_DISABLED()
        self.start_button.config(text="Đang đo...")
        self.root.update_idletasks()
        
        threading.Thread(target=measurement_thread_cal, 
                         args=(app_state, self.update_gui_cal), daemon=True).start()

    def start_meas_after_cal(self):
        self.clear_data()
        app_state = self.validate_and_prep_measurement()
        if not app_state:
            self.button_NORMAL()
            return
            
        self.button_DISABLED()
        self.mbcal_button.config(text="Đang đo...")
        self.root.update_idletasks()

        threading.Thread(target=measurement_thread_after_cal, 
                         args=(app_state, self.update_gui_after_cal), daemon=True).start()

    def start_meas_onepoint(self):
        self.clear_data()
        app_state = self.validate_and_prep_measurement()
        if not app_state:
            self.button_NORMAL()
            return
        
        # Đối với đo ngẫu nhiên, ta sử dụng step_var để xác định số lần lặp, không phải bước nhảy
        try:
            step_val_random = round(float(self.step_var.get()), 3) if self.step_var.get().replace(".", "", 1).isdigit() else 0.1
            app_state['measurement_vars']['step_val'] = step_val_random
        except ValueError:
            app_state['measurement_vars']['step_val'] = 0.1

        self.button_DISABLED()
        self.magain_button.config(text="Đang đo...")
        self.root.update_idletasks()

        threading.Thread(target=measurement_thread_onepoint, 
                         args=(app_state, self.update_gui_onepoint), daemon=True).start()
    
    def calib_send_wrapper(self):
        # Cập nhật hệ số a, b vào app_state trước khi gửi
        self.app_state['data_vars']['a'] = self.a 
        self.app_state['data_vars']['b'] = self.b
        calib_send(self.app_state)
        
    # --- Phương thức cập nhật GUI (Chạy trên main thread) ---

    def update_gui_cal(self, value, vbat, dmm, delta, deltamax, deltamin, hea, heb):
        self.a, self.b = hea, heb # Cập nhật hệ số vào thuộc tính của class
        
        self.result_check.delete("1.0", tk.END)
        self.result_text.delete("1.0", tk.END)
        self.result_check.insert(tk.END, f"EMax = {deltamax}mV \nEmin = {deltamin}mV \nHệ số a = {hea}\nHệ số b = {heb}\n")
        self.result_check.see(tk.END)
        self.result_text.insert(tk.END, f"VSET = {value}V \nBAT = {vbat} \nDMM = {dmm} \nDelta = {delta}\n\n")
        self.result_text.see(tk.END)
        
        # Cập nhật đồ thị
        canvas = self.app_state['plot_vars']['canvas']
        update_plot_Vset(self.ax[0, 0], self.voltages, self.bat_values, self.dmm_values, canvas)
        update_plot_bat_dmm(self.ax[0, 1], self.bat_values, self.dmm_values, canvas)

    def update_gui_after_cal(self, value, vbat, dmm, delta, deltamax, deltamin, hea, heb):
        self.result_check.delete("1.0", tk.END)
        self.result_text.delete("1.0", tk.END)
        self.result_check.insert(tk.END, f"EMax = {deltamax}mV \nEmin = {deltamin}mV \nHệ số a = {hea}\nHệ số b = {heb}\n")
        self.result_check.see(tk.END)
        self.result_text.insert(tk.END, f"VSET = {value}V \nDMM = {vbat} \nKEYSIGHT = {dmm} \nDelta = {delta}\n\n")
        self.result_text.see(tk.END)
        
        # Cập nhật đồ thị
        canvas = self.app_state['plot_vars']['canvas']
        update_plot_meas_after_cal(self.ax[1, 1], self.voltages, self.bat_values, self.dmm_values, canvas)

    def update_gui_onepoint(self, value, vbat, dmm, delta, deltamax, deltamin):
        self.result_check.delete("1.0", tk.END)
        self.result_text.delete("1.0", tk.END)
        self.result_check.insert(tk.END, f"EMax = {deltamax}mV \nEmin = {deltamin}mV\n")
        self.result_check.see(tk.END)
        self.result_text.insert(tk.END, f"VSET = {value}V \nDMM = {vbat} \nKeysight = {dmm} \nDelta = {delta}\n\n")
        self.result_text.see(tk.END)
        
        # Cập nhật đồ thị
        canvas = self.app_state['plot_vars']['canvas']
        update_plot_meas_onepoint(self.ax[1, 0], self.bat_values, self.dmm_values, canvas)

    # --- Phương thức gọi hàm tiện ích (Wrapper) ---
    
    def clear_data(self):
        # Cập nhật hệ số a, b vào data_vars trước khi clear
        self.app_state['data_vars']['a'] = self.a
        self.app_state['data_vars']['b'] = self.b
        
        clear_data_and_plots(self.app_state['data_vars'], self.ax, self.canvas)
        self.button_NORMAL()

    def save_setup_wrapper(self):
        # Lấy tất cả biến Tkinter cần lưu
        variables = {k: getattr(self, k) for k in self.app_state['device_vars']}
        variables['stepmin_var'] = self.stepmin_var
        variables['stepmax_var'] = self.stepmax_var
        variables['step_var'] = self.step_var
        save_setup(variables)

    def load_setup_wrapper(self):
        # Lấy tất cả biến Tkinter cần tải
        variables = {k: getattr(self, k) for k in self.app_state['device_vars']}
        variables['stepmin_var'] = self.stepmin_var
        variables['stepmax_var'] = self.stepmax_var
        variables['step_var'] = self.step_var
        load_setup(variables)

    def sendcmd_check_wrapper(self):
        sendcmd_check(self.cmd_var1, self.bat_com_var, self.Baud_bat_com_var, self.result_check)

    def reload_devices_wrapper(self):
        reload_devices(self.pow_com_combobox, self.bat_com_combobox, self.gpib_combobox)