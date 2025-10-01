# main.py
import tkinter as tk
import matplotlib.pyplot as plt
from gui import MeasurementApp

if __name__ == "__main__":
    # Khởi tạo Tkinter
    root = tk.Tk()
    root.title("Đo lường COM & GPIB")

    # Khởi tạo Matplotlib figure và axes
    fig, ax = plt.subplots(2, 2, figsize=(12, 10))
    plt.close(fig) # Ngăn không cho figure hiển thị ngoài cửa sổ Tkinter

    # Khởi tạo ứng dụng, truyền root, fig, và ax.
    # Canvas sẽ được tạo bên trong MeasurementApp sau khi left_frame được tạo.
    app = MeasurementApp(root, fig, ax) # CHỈ TRUYỀN root, fig, ax

    # Chạy vòng lặp chính của Tkinter
    root.mainloop()