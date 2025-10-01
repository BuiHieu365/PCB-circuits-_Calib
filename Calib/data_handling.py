# data_handling.py
import csv
import datetime
import matplotlib.pyplot as plt
import numpy as np
from tkinter import messagebox

def save_to_csv(data, tenfile_var, is_cal_data=True): 
    """Lưu dữ liệu đo lường vào tệp CSV"""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S") 
    tenfile1 = tenfile_var.get()
    
    if is_cal_data:
        filename = f"Hieu Chuan_ {tenfile1}_{timestamp}.csv" 
    else:
        filename = f"Sau Hieu Chuan_ {tenfile1}_{timestamp}.csv" 
        
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["VSET (V)", "BAT Voltage (mV)", "DMM Voltage (mV)", "Delta (mV)"])
        # data_records có 4 cột: VSET, Vbat, DMM, Delta
        writer.writerows(data)
    
    print(f"Đã lưu dữ liệu vào {filename}") # In ra console để debug

def update_plot_meas_after_cal(ax, voltages, bat_values, dmm_values, canvas):
    ax.clear()
    ax.plot(voltages, bat_values, label="DMM Board", marker='o')
    ax.plot(voltages, dmm_values, label="Keysight", marker='s')
    ax.set_xlabel("VSET (V)")
    ax.set_ylabel("Voltage (mV)")
    ax.set_title("DMM and Keysight Measurements After Cal")
    ax.legend()
    canvas.draw()

def update_plot_meas_onepoint(ax, bat_values, dmm_values, canvas):
    ax.clear()
    # Chú ý: Plot này có vẻ bị ngược trục X và Y so với tên hàm, 
    # trong mã gốc là Keysight (mV) ở X và DMM (mV) ở Y. Giữ nguyên theo mã gốc.
    ax.plot(bat_values, dmm_values, label="Measurements", marker='o') 
    ax.set_xlabel("Keysight (mV)")
    ax.set_ylabel("DMM (mV)")
    ax.set_title("Measurements Random Point")
    ax.legend()
    canvas.draw()
    
def update_plot_Vset(ax, voltages, bat_values, dmm_values, canvas):
    ax.clear()
    ax.plot(voltages, bat_values, label="DMM Board", marker='o')
    ax.plot(voltages, dmm_values, label="Keysight Voltage", marker='s')
    ax.set_xlabel("VSET (V)")
    ax.set_ylabel("Voltage (mV)")
    ax.set_title("DMM and Keysight Measurements Before Cal")
    ax.legend()
    canvas.draw()
    
def update_plot_bat_dmm(ax, bat_values, dmm_values, canvas):
    ax.clear()
    # Giữ nguyên theo mã gốc (Keysight ở X, DMM ở Y)
    ax.plot(dmm_values, bat_values, label="Calibration", marker='o')
    ax.set_xlabel("Keysight (mV)")
    ax.set_ylabel("DMM (mV)")
    ax.set_title("Calibration")
    ax.legend()
    canvas.draw()

def clear_data_and_plots(data_vars, axes, canvas):
    """Xóa dữ liệu và đặt lại đồ thị"""
    data_vars['result_text'].delete("1.0", 'end')
    data_vars['result_check'].delete("1.0", 'end')
    
    data_vars['voltages'].clear()
    data_vars['bat_values'].clear()
    data_vars['dmm_values'].clear()
    data_vars['data_records'].clear()
    
    data_vars['a'] = 0
    data_vars['b'] = 0
    
    # Reset các plot
    axes[0, 0].clear()
    axes[0, 0].set_xlabel("VSET (V)")
    axes[0, 0].set_ylabel("Voltage (mV)")
    axes[0, 0].set_title("DMM and Keysight Measurements Before Cal")
    axes[0, 0].legend()
    
    axes[0, 1].clear()
    axes[0, 1].set_xlabel("Keysight (mV)")
    axes[0, 1].set_ylabel("DMM (mV)")
    axes[0, 1].set_title("Calibration")
    axes[0, 1].legend()
    
    axes[1, 0].clear()
    axes[1, 0].set_xlabel("Keysight (mV)")
    axes[1, 0].set_ylabel("DMM (mV)")
    axes[1, 0].set_title("Measurements Random Point")
    axes[1, 0].legend()
    
    axes[1, 1].clear()
    axes[1, 1].set_xlabel("VSET (V)")
    axes[1, 1].set_ylabel("Voltage (mV)")
    axes[1, 1].set_title("DMM and Keysight Measurements After Cal")
    axes[1, 1].legend()
    
    canvas.draw()
    
    data_vars['stop_flag'].clear()
    data_vars['is_paused'].set()