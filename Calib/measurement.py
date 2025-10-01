# measurement.py
import threading
import time
import pyvisa
import numpy as np
import random
from tkinter import messagebox
from utils import send_command
from data_handling import save_to_csv

# Hàm hỗ trợ để khởi tạo kết nối GPIB
def initialize_gpib(gpib_address):
    try:
        rm = pyvisa.ResourceManager()
        device = rm.open_resource(gpib_address)
        return device
    except Exception as e:
        messagebox.showerror("Lỗi", f"Không thể kết nối GPIB: {e}")
        return None

# Luồng đo chính cho hiệu chuẩn (Calibration)
def measurement_thread_cal(app_state, update_gui_cal):
    
    # Rút gọn truy cập biến để mã dễ đọc hơn
    dev_vars = app_state['device_vars']
    meas_vars = app_state['measurement_vars']
    data_vars = app_state['data_vars']
    
    data_vars['a'] = 0
    data_vars['b'] = 0
    data_vars['voltages'].clear()
    data_vars['bat_values'].clear()
    data_vars['dmm_values'].clear()
    data_vars['data_records'].clear()
    
    port_pow, baudrate_pow = dev_vars['pow_com_var'].get(), dev_vars['Baud_pow_com_var'].get()
    port_bat, baudrate_bat = dev_vars['bat_com_var'].get(), dev_vars['Baud_bat_com_var'].get()
    gpib_address = dev_vars['gpib_var'].get()
    KD, Ch1, Ch2 = dev_vars['KD_var'].get(), dev_vars['CH1'].get(), dev_vars['CH2'].get()
    minstep, maxstep, step_val = meas_vars['minstep'], meas_vars['maxstep'], meas_vars['step_val']
    
    device_1 = initialize_gpib(gpib_address)
    if not device_1:
        app_state['gui_funcs']['button_NORMAL']()
        return

    send_command(port_pow, baudrate_pow, 'OUT1\n')
    time.sleep(0.5)
    
    # Kiểm tra ID ADC
    response_com1 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')
    response_com2 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')
    
    if response_com1 != response_com2 or response_com1 == '65535':
        messagebox.showerror("Lỗi", "Không thể xác nhận ID ADC.")
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()
        return

    deltamax = -10
    deltamin = 10
    sumX, sumY, sumXY, sumZ = 0, 0, 0, 0
    N = 0

    try:
        # np.arange có thể tạo ra lỗi float point, nên cẩn thận
        steps = np.arange(minstep, maxstep + step_val, step_val)
        
        for value in steps:
            if data_vars['stop_flag'].is_set():
                break
            data_vars['is_paused'].wait()
                
            value = round(value, 3)
            command = f"VSET1:{value}\n"
            send_command(port_pow, baudrate_pow, command)
            time.sleep(0.5) # Chờ nguồn ổn định
            
            read_cmd = ''
            if Ch1 == 1:
                read_cmd = f'READ_BAT:{KD}\n'
            elif Ch2 == 1:
                read_cmd = f'READ_DMM:{KD}\n'

            response_vbat = send_command(port_bat, baudrate_bat, read_cmd)
            device_1.write("MEAS:VOLT:DC?")
            response_dmm = device_1.read()
            
            try:
                vbat = round(float(response_vbat), 8)
                dmm = round(float(response_dmm) * 1000, 8)
            except ValueError:
                # Xử lý trường hợp không đọc được giá trị hợp lệ
                print("Lỗi đọc giá trị từ thiết bị. Bỏ qua điểm này.")
                continue

            delta = round(vbat - dmm, 10)
            
            deltamax = max(deltamax, delta)
            deltamin = min(deltamin, delta)
            
            sumX += vbat
            sumY += dmm
            sumXY += vbat * dmm
            sumZ += vbat * vbat
            N += 1 
            
            if N * sumZ - sumX * sumX != 0:
                data_vars['a'] = ((N * sumXY) - (sumX * sumY)) / ((N * sumZ) - (sumX * sumX))
            else:
                data_vars['a'] = 0
            
            if N != 0:
                data_vars['b'] = (sumY - (data_vars['a'] * sumX)) / N
            else:
                data_vars['b'] = 0
            
            data_vars['voltages'].append(value)
            data_vars['bat_values'].append(vbat)
            data_vars['dmm_values'].append(dmm)
            data_vars['data_records'].append([value, vbat, dmm, delta])
            
            app_state['root'].after(0, lambda v=value, vb=vbat, dm=dmm, d=delta, dma=deltamax, dmi=deltamin, ha=data_vars['a'], hb=data_vars['b']: update_gui_cal(v, vb, dm, d, dma, dmi, ha, hb))

        # Kết thúc đo
        send_command(port_pow, baudrate_pow, "VSET1:0.0\n")
        
        if not data_vars['stop_flag'].is_set():
            save_to_csv(data_vars['data_records'], dev_vars['tenfile'], is_cal_data=True)
            messagebox.showinfo("Hoàn thành", "Đã hiệu chuẩn xong.")
        else:
            messagebox.showinfo("Thông báo", "Đã dừng quá trình đo lường.")
            
    except Exception as e:
        messagebox.showerror("Lỗi trong quá trình đo", str(e))
        
    finally:
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()
        data_vars['data_records'].clear()

# Hàm gửi hệ số hiệu chuẩn
def calib_send(app_state):
    
    dev_vars = app_state['device_vars']
    data_vars = app_state['data_vars']
    
    Ch2 = dev_vars['CH2'].get()
    Ch1 = dev_vars['CH1'].get()
    port_bat = dev_vars['bat_com_var'].get()
    baudrate_bat = dev_vars['Baud_bat_com_var'].get()
    KD = dev_vars['KD_var'].get()
    a, b = data_vars['a'], data_vars['b']
    
    try:
        if not dev_vars['stepmax_var1'].get().replace(".", "", 1).isdigit():
            maxstep = 0
        else:
            maxstep = round(float(dev_vars['stepmax_var1'].get()), 3)
    except ValueError:
        messagebox.showwarning("Cảnh báo", "Giá trị khoảng đo max không hợp lệ.")
        return
    
    if not port_bat:
        messagebox.showwarning("Cảnh báo", "Vui lòng chọn cổng COM.")
        return
        
    if Ch1 == 1 and Ch2 == 0:
        command = f"Calibration:1:{maxstep}:{KD}:{a}:{b}\n"
    elif Ch1 == 0 and Ch2 == 1:
        command = f"Calibration:2:{maxstep}:{KD}:{a}:{b}\n"
    else:
        messagebox.showwarning("Cảnh báo", "Vui lòng chọn đúng một kênh để ghi Cal.")
        return
    
    send_command(port_bat, baudrate_bat, command)
    
    # Hiển thị hệ số
    app_state['gui_vars']['result_check'].delete("1.0", 'end')
    app_state['gui_vars']['result_check'].insert('end', f"Hệ số a = {a} \nHệ số b = {b} \ny = {a}x+{b}\n")
    app_state['gui_vars']['result_check'].see('end')
    
    # Đọc lại để kiểm tra
    response_com1 = send_command(port_bat, baudrate_bat,"Read_Calibration:4\n")
    app_state['gui_vars']['result_check'].insert('end', f"\nResponse Read_Calibration: {response_com1}\n")
    app_state['gui_vars']['result_check'].see('end')
    
    messagebox.showinfo("Thông báo", "Đã gửi hệ số hiệu chuẩn")

# Luồng đo sau hiệu chuẩn (After Calibration)
def measurement_thread_after_cal(app_state, update_gui_after_cal):
    
    dev_vars = app_state['device_vars']
    meas_vars = app_state['measurement_vars']
    data_vars = app_state['data_vars']
    
    data_vars['voltages'].clear()
    data_vars['bat_values'].clear()
    data_vars['dmm_values'].clear()
    data_vars['data_records'].clear()
    
    port_pow, baudrate_pow = dev_vars['pow_com_var'].get(), dev_vars['Baud_pow_com_var'].get()
    port_bat, baudrate_bat = dev_vars['bat_com_var'].get(), dev_vars['Baud_bat_com_var'].get()
    gpib_address = dev_vars['gpib_var'].get()
    KD, Ch1, Ch2 = dev_vars['KD_var'].get(), dev_vars['CH1'].get(), dev_vars['CH2'].get()
    minstep, maxstep, step_val = meas_vars['minstep'], meas_vars['maxstep'], meas_vars['step_val']

    device_1 = initialize_gpib(gpib_address)
    if not device_1:
        app_state['gui_funcs']['button_NORMAL']()
        return

    send_command(port_pow, baudrate_pow, 'OUT1\n')
    time.sleep(0.5)
    response_com1 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')
    response_com2 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')

    if response_com1 != response_com2 or response_com1 == '65535':
        messagebox.showerror("Lỗi", "Không thể xác nhận ID ADC.")
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()
        return

    deltamax = -10
    deltamin = 10
    
    try:
        steps = np.arange(minstep, maxstep + step_val, step_val)

        for value in steps:
            if data_vars['stop_flag'].is_set():
                break
            data_vars['is_paused'].wait()
                
            value = round(value, 3)
            command = f"VSET1:{value}\n"
            send_command(port_pow, baudrate_pow, command)
            time.sleep(0.5)
            
            read_cmd = ''
            if Ch1 == 1:
                read_cmd = f'READ_BAT_Calib:{KD}\n' # Lệnh đọc sau hiệu chuẩn
            elif Ch2 == 1:
                read_cmd = f'READ_DMM_Calib:{KD}\n' # Lệnh đọc sau hiệu chuẩn

            response_vbat = send_command(port_bat, baudrate_bat, read_cmd)
            device_1.write("MEAS:VOLT:DC?")
            response_dmm = device_1.read()
            
            try:
                vbat = round(float(response_vbat), 8)
                dmm = round(float(response_dmm) * 1000, 8)
            except ValueError:
                print("Lỗi đọc giá trị từ thiết bị. Bỏ qua điểm này.")
                continue

            delta = round(vbat - dmm, 10)
            
            deltamax = max(deltamax, delta)
            deltamin = min(deltamin, delta)
            
            data_vars['voltages'].append(value)
            data_vars['bat_values'].append(vbat)
            data_vars['dmm_values'].append(dmm)
            data_vars['data_records'].append([value, vbat, dmm, delta])
            
            app_state['root'].after(0, lambda v=value, vb=vbat, dm=dmm, d=delta, dma=deltamax, dmi=deltamin, ha=data_vars['a'], hb=data_vars['b']: update_gui_after_cal(v, vb, dm, d, dma, dmi, ha, hb))

        # Kết thúc đo
        send_command(port_pow, baudrate_pow, "VSET1:0.0\n")
        
        if not data_vars['stop_flag'].is_set():
            save_to_csv(data_vars['data_records'], dev_vars['tenfile'], is_cal_data=False)
            app_state['gui_vars']['mbcal_button'].config(text="Đo sau Hiệu chuẩn")
            messagebox.showinfo("Hoàn thành", "Đã đo xong")
        else:
            messagebox.showinfo("Thông báo", "Đã dừng quá trình đo.")
            
    except Exception as e:
        messagebox.showerror("Lỗi trong quá trình đo", str(e))
        
    finally:
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()
        data_vars['data_records'].clear()

# Luồng đo ngẫu nhiên (One Point)
def measurement_thread_onepoint(app_state, update_gui_onepoint):
    
    dev_vars = app_state['device_vars']
    meas_vars = app_state['measurement_vars']
    data_vars = app_state['data_vars']
    
    data_vars['voltages'].clear()
    data_vars['bat_values'].clear()
    data_vars['dmm_values'].clear()
    
    port_pow, baudrate_pow = dev_vars['pow_com_var'].get(), dev_vars['Baud_pow_com_var'].get()
    port_bat, baudrate_bat = dev_vars['bat_com_var'].get(), dev_vars['Baud_bat_com_var'].get()
    gpib_address = dev_vars['gpib_var'].get()
    KD, Ch1, Ch2 = dev_vars['KD_var'].get(), dev_vars['CH1'].get(), dev_vars['CH2'].get()
    minstep, maxstep, step_val = meas_vars['minstep'], meas_vars['maxstep'], meas_vars['step_val']

    device_1 = initialize_gpib(gpib_address)
    if not device_1:
        app_state['gui_funcs']['button_NORMAL']()
        return
    
    send_command(port_pow, baudrate_pow, 'OUT1\n')
    time.sleep(0.5)
    response_com1 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')
    response_com2 = send_command(port_bat, baudrate_bat, 'ID_ADC\n')
    
    if response_com1 != response_com2 or response_com1 == '65535':
        messagebox.showerror("Lỗi", "Không thể xác nhận ID ADC")
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()
        return

    deltamax = -10
    deltamin = 10
    
    try:
        # Số lần lặp
        i = int((maxstep - minstep) / step_val) + 1
        k = 0
        
        while k < i and not data_vars['stop_flag'].is_set():
            data_vars['is_paused'].wait()
            
            # Chọn giá trị ngẫu nhiên
            value = round(random.uniform(minstep, maxstep), 3)
            command = f"VSET1:{value}\n"
            send_command(port_pow, baudrate_pow, command)
            time.sleep(0.2)
            
            read_cmd = ''
            if Ch1 == 1:
                read_cmd = f'READ_BAT_Calib:{KD}\n' # Lệnh đọc sau hiệu chuẩn
            elif Ch2 == 1:
                read_cmd = f'READ_DMM_Calib:{KD}\n' # Lệnh đọc sau hiệu chuẩn
            
            response_vbat = send_command(port_bat, baudrate_bat, read_cmd)
            device_1.write("MEAS:VOLT:DC?")
            response_dmm = device_1.read()
            
            try:
                vbat = round(float(response_vbat), 8)
                dmm = round(float(response_dmm) * 1000, 8)
            except ValueError:
                print("Lỗi đọc giá trị từ thiết bị. Bỏ qua điểm này.")
                continue

            delta = round(vbat - dmm, 10)
            
            deltamax = max(deltamax, delta)
            deltamin = min(deltamin, delta)
            
            data_vars['bat_values'].append(vbat)
            data_vars['dmm_values'].append(dmm)
            
            app_state['root'].after(0, lambda v=value, vb=vbat, dm=dmm, d=delta, dma=deltamax, dmi=deltamin: update_gui_onepoint(v, vb, dm, d, dma, dmi))
            k += 1

        # Kết thúc đo
        send_command(port_pow, baudrate_pow, "VSET1:0.0\n")
        
        if not data_vars['stop_flag'].is_set():
            app_state['gui_vars']['magain_button'].config(text="Đo ngẫu nhiên")
            messagebox.showinfo("Hoàn thành", "Đã đo xong.")
        else:
            messagebox.showinfo("Thông báo", "Đã dừng quá trình đo.")

    except Exception as e:
        messagebox.showerror("Lỗi trong quá trình đo", str(e))
        
    finally:
        device_1.close()
        app_state['gui_funcs']['button_NORMAL']()