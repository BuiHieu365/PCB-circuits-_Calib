# utils.py
import serial.tools.list_ports
import pyvisa
import configparser
from tkinter import messagebox, filedialog
import datetime
import csv

def get_com_ports():
    """Quét và trả về danh sách các cổng COM có sẵn"""
    ports = serial.tools.list_ports.comports()
    return [port.device for port in ports]

def get_gpib_resources():
    """Tự động tìm các thiết bị GPIB có sẵn"""
    try:
        rm = pyvisa.ResourceManager()
        return rm.list_resources()
    except Exception as e:
        messagebox.showerror("Lỗi", f"Không thể tìm GPIB: {e}")
        return []

def send_command(port, baudrate, command):
    """Gửi lệnh tới cổng COM và nhận phản hồi"""
    try:
        # Giả định thiết bị không có flow control, timeout 2s
        with serial.Serial(port, baudrate, timeout=2) as ser:
            ser.write(command.encode('utf-8'))
            # Đọc cho đến khi gặp dòng mới hoặc timeout
            response = ser.read_until().decode('utf-8') 
            return response.strip()
    except Exception as e:
        # Không show error box trong luồng đo chính để tránh làm gián đoạn
        print(f"Lỗi khi gửi lệnh tới {port}: {e}")
        return None

def save_setup(variables):
    """Lưu các thông số cấu hình vào file .ini"""
    config = configparser.ConfigParser()
    config['SETUP'] = {
        'ten_file': variables['tenfile'].get(),
        'ch1': variables['CH1'].get(),
        'ch2': variables['CH2'].get(),
        'of2': variables['OF2'].get(),
        'he_so_kd': variables['KD_var'].get(),
        'min_step': variables['stepmin_var'].get(),
        'max_step': variables['stepmax_var'].get(),
        'step': variables['step_var'].get(),
        'min_step_cal': variables['stepmin_var1'].get(),
        'max_step_cal': variables['stepmax_var1'].get(),
    }
    file_path = filedialog.asksaveasfilename(defaultextension=".ini",
                                             filetypes=[("INI files", "*.ini"), ("All files", "*.*")])
    if file_path:
        with open(file_path, 'w') as configfile:
            config.write(configfile)
        messagebox.showinfo("Thông báo", "Đã lưu cấu hình thành công!")

def load_setup(variables):
    """Tải các thông số cấu hình từ file .ini"""
    file_path = filedialog.askopenfilename(defaultextension=".ini",
                                           filetypes=[("INI files", "*.ini"), ("All files", "*.*")])
    if file_path:
        config = configparser.ConfigParser()
        config.read(file_path)
        if 'SETUP' in config:
            setup = config['SETUP']
            try:
                variables['tenfile'].set(setup.get('ten_file', ''))
                variables['CH1'].set(int(setup.get('ch1', 0)))
                variables['CH2'].set(int(setup.get('ch2', 0)))
                variables['OF2'].set(int(setup.get('of2', 0)))
                variables['KD_var'].set(setup.get('he_so_kd', ''))
                variables['stepmin_var'].set(setup.get('min_step', ''))
                variables['stepmax_var'].set(setup.get('max_step', ''))
                variables['step_var'].set(setup.get('step', ''))
                variables['stepmin_var1'].set(setup.get('min_step_cal', ''))
                variables['stepmax_var1'].set(setup.get('max_step_cal', ''))
                messagebox.showinfo("Thông báo", "Đã tải cấu hình thành công!")
            except Exception as e:
                messagebox.showerror("Lỗi", f"Lỗi khi tải dữ liệu cấu hình: {e}")
        else:
            messagebox.showerror("Lỗi", "Tệp cấu hình không hợp lệ.")
            
def sendcmd_check(cmd_var1, bat_com_var, Baud_bat_com_var, result_check):
    """Gửi lệnh kiểm tra và hiển thị kết quả"""
    cmd = cmd_var1.get()
    port_bat = bat_com_var.get()
    baudrate_bat = Baud_bat_com_var.get()
    
    if port_bat and baudrate_bat:
        response = send_command(port_bat, baudrate_bat, f'{cmd}\n')
        result_check.delete("1.0", 'end')
        result_check.insert('end', f"Response: {response}\n")
        result_check.see('end')
    else: 
        messagebox.showinfo("Lỗi","Vui lòng chọn cổng COM và Baudrate")

def reload_devices(pow_com_combobox, bat_com_combobox, gpib_combobox):
    """Tải lại danh sách cổng COM và tài nguyên GPIB"""
    com_ports = get_com_ports()
    gpib_resources = get_gpib_resources()
    pow_com_combobox['values'] = com_ports
    bat_com_combobox['values'] = com_ports
    gpib_combobox['values'] = gpib_resources