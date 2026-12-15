import sys
import os
import importlib
import threading
import queue
import time
import subprocess
from tkinter import filedialog
import customtkinter as ctk

# Thiết lập giao diện CustomTkinter
ctk.set_appearance_mode("System")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

# Import bot từ file tool.py
try:
    import tool
    from tool import AutoBot
except ImportError:
    print("[-] Không tìm thấy file tool.py hoặc các thư viện cần thiết trong cùng thư mục.")
    sys.exit(1)

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Cấu hình cửa sổ
        self.title("TFT AUTO BOT - MUMU PLAYER & LDPLAYER")
        self.geometry("1000x740")

        # Hàng đợi chứa logs từ bot gửi lên GUI
        self.log_queue = queue.Queue()

        # Tạo luồng chứa các Thread bot đang hoạt động
        self.bot_threads = []
        self.acc_queue = queue.Queue()

        # Đường dẫn file tài khoản
        self.account_file = "accounts.txt"

        # Khởi tạo layout grid
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # ==========================================
        # 1. SIDEBAR (CỘT BÊN TRÁI)
        # ==========================================
        self.sidebar_frame = ctk.CTkFrame(self, width=320, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        # Tiêu đề Sidebar
        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="TFT AUTO BOT", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        # --- QUẢN LÝ TÀI KHOẢN ---
        self.acc_frame = ctk.CTkLabel(self.sidebar_frame, text="Quản lý Tài Khoản", font=ctk.CTkFont(size=14, weight="bold"))
        self.acc_frame.grid(row=1, column=0, padx=20, pady=(10, 5), sticky="w")

        # Ô nhập tài khoản & mật khẩu
        self.entry_user = ctk.CTkEntry(self.sidebar_frame, placeholder_text="Tên tài khoản (Email/User)")
        self.entry_user.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        self.entry_pass = ctk.CTkEntry(self.sidebar_frame, placeholder_text="Mật khẩu", show="*")
        self.entry_pass.grid(row=3, column=0, padx=20, pady=5, sticky="ew")

        # Nút chức năng Tài khoản
        self.btn_add_acc = ctk.CTkButton(self.sidebar_frame, text="Thêm Tài Khoản", command=self.add_account)
        self.btn_add_acc.grid(row=4, column=0, padx=20, pady=5, sticky="ew")

        # Listbox tài khoản
        self.acc_listbox_label = ctk.CTkLabel(self.sidebar_frame, text="Danh sách tài khoản (accounts.txt):", font=ctk.CTkFont(size=12))
        self.acc_listbox_label.grid(row=5, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.textbox_accs = ctk.CTkTextbox(self.sidebar_frame, height=180)
        self.textbox_accs.grid(row=6, column=0, padx=20, pady=5, sticky="ew")

        # Nút tải lại danh sách tài khoản
        self.btn_refresh_acc = ctk.CTkButton(self.sidebar_frame, text="Cập nhật File Tài Khoản", command=self.save_accounts_from_ui, fg_color="gray")
        self.btn_refresh_acc.grid(row=7, column=0, padx=20, pady=5, sticky="ew")

        # Tùy chọn giao diện Light/Dark
        self.appearance_mode_label = ctk.CTkLabel(self.sidebar_frame, text="Chế độ giao diện:", anchor="w")
        self.appearance_mode_label.grid(row=8, column=0, padx=20, pady=(15, 0))
        self.appearance_mode_optionemenu = ctk.CTkOptionMenu(self.sidebar_frame, values=["Dark", "Light", "System"], command=self.change_appearance_mode)
        self.appearance_mode_optionemenu.grid(row=9, column=0, padx=20, pady=(5, 20))

        # ==========================================
        # 2. MAIN AREA (KHU VỰC CHÍNH BÊN PHẢI)
        # ==========================================
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, padx=15, pady=15, sticky="nsew")
        self.main_frame.grid_rowconfigure(3, weight=1)
        self.main_frame.grid_columnconfigure(0, weight=1)

        # --- PANEL THÔNG TIN ADB & GIẢ LẬP ---
        self.device_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.device_frame.grid(row=0, column=0, padx=20, pady=(15, 10), sticky="ew")
        self.device_frame.grid_columnconfigure(0, weight=1)

        self.lbl_devices = ctk.CTkLabel(self.device_frame, text="Thiết bị ADB đang kết nối: Đang quét...", font=ctk.CTkFont(size=14, weight="bold"))
        self.lbl_devices.grid(row=0, column=0, padx=5, pady=5, sticky="w")

        self.btn_scan_devices = ctk.CTkButton(self.device_frame, text="Quét Thiết Bị", width=120, command=self.scan_devices)
        self.btn_scan_devices.grid(row=0, column=1, padx=5, pady=5, sticky="e")

        # Cấu hình đường dẫn ADB & Port MuMu
        self.adb_frame = ctk.CTkFrame(self.device_frame, fg_color="transparent")
        self.adb_frame.grid(row=1, column=0, columnspan=2, padx=5, pady=(5, 0), sticky="ew")
        self.adb_frame.grid_columnconfigure(1, weight=1)

        self.lbl_adb = ctk.CTkLabel(self.adb_frame, text="Đường dẫn ADB:")
        self.lbl_adb.grid(row=0, column=0, padx=(0, 8), pady=3, sticky="w")

        self.entry_adb = ctk.CTkEntry(self.adb_frame, placeholder_text=r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe")
        self.entry_adb.grid(row=0, column=1, padx=5, pady=3, sticky="ew")
        self.entry_adb.insert(0, tool.ADB)

        self.btn_browse_adb = ctk.CTkButton(self.adb_frame, text="Chọn ADB", width=90, command=self.browse_adb)
        self.btn_browse_adb.grid(row=0, column=2, padx=(5, 0), pady=3, sticky="e")

        self.lbl_mumu_ports = ctk.CTkLabel(self.adb_frame, text="Port MuMu (tùy chọn):")
        self.lbl_mumu_ports.grid(row=1, column=0, padx=(0, 8), pady=3, sticky="w")

        self.entry_mumu_ports = ctk.CTkEntry(self.adb_frame, placeholder_text="Để trống để tự quét 16384, 16416,... và 7555 (hoặc nhập vd: 16384, 16416)")
        self.entry_mumu_ports.grid(row=1, column=1, columnspan=2, padx=(5, 0), pady=3, sticky="ew")

        # --- PANEL CẤU HÌNH THAM SỐ (SETTINGS) ---
        self.settings_frame = ctk.CTkFrame(self.main_frame)
        self.settings_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.settings_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        # Cài đặt threshold nút thường
        self.lbl_th_norm = ctk.CTkLabel(self.settings_frame, text="Threshold Thường (0.1-1.0):")
        self.lbl_th_norm.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.entry_th_norm = ctk.CTkEntry(self.settings_frame, placeholder_text="0.75", width=80)
        self.entry_th_norm.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.entry_th_norm.insert(0, "0.75")

        # Cài đặt threshold nút thoát
        self.lbl_th_thoat = ctk.CTkLabel(self.settings_frame, text="Threshold Thoát (0.1-1.0):")
        self.lbl_th_thoat.grid(row=0, column=2, padx=10, pady=10, sticky="w")
        self.entry_th_thoat = ctk.CTkEntry(self.settings_frame, placeholder_text="0.65", width=80)
        self.entry_th_thoat.grid(row=0, column=3, padx=10, pady=10, sticky="w")
        self.entry_th_thoat.insert(0, "0.65")

        # Cài đặt tọa độ dự phòng nút thoát
        self.lbl_x_thoat = ctk.CTkLabel(self.settings_frame, text="Tọa độ X Thoát dự phòng:")
        self.lbl_x_thoat.grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.entry_x_thoat = ctk.CTkEntry(self.settings_frame, placeholder_text="1072", width=80)
        self.entry_x_thoat.grid(row=1, column=1, padx=10, pady=10, sticky="w")
        self.entry_x_thoat.insert(0, "1072")

        self.lbl_y_thoat = ctk.CTkLabel(self.settings_frame, text="Tọa độ Y Thoát dự phòng:")
        self.lbl_y_thoat.grid(row=1, column=2, padx=10, pady=10, sticky="w")
        self.entry_y_thoat = ctk.CTkEntry(self.settings_frame, placeholder_text="536", width=80)
        self.entry_y_thoat.grid(row=1, column=3, padx=10, pady=10, sticky="w")
        self.entry_y_thoat.insert(0, "536")

        # --- BẢNG ĐIỀU KHIỂN & ĐỒNG BỘ NÚT BẤM (CONTROL PANEL) ---
        self.control_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.control_frame.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        
        self.btn_start = ctk.CTkButton(self.control_frame, text="BẮT ĐẦU BOT", fg_color="green", hover_color="darkgreen", height=40, font=ctk.CTkFont(size=14, weight="bold"), command=self.start_bot)
        self.btn_start.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        
        self.btn_pause = ctk.CTkButton(self.control_frame, text="TẠM DỪNG", fg_color="orange", hover_color="darkorange", height=40, font=ctk.CTkFont(size=14, weight="bold"), command=self.pause_bot)
        self.btn_pause.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        
        self.btn_stop = ctk.CTkButton(self.control_frame, text="DỪNG BOT", fg_color="red", hover_color="darkred", height=40, font=ctk.CTkFont(size=14, weight="bold"), command=self.stop_bot)
        self.btn_stop.grid(row=0, column=2, padx=5, pady=5, sticky="ew")

        # Cấu hình co giãn các cột nút bấm
        self.control_frame.grid_columnconfigure((0, 1, 2), weight=1)

        # --- BẢNG LOG HOẠT ĐỘNG ---
        self.log_frame = ctk.CTkFrame(self.main_frame)
        self.log_frame.grid(row=3, column=0, padx=20, pady=(10, 15), sticky="nsew")
        self.log_frame.grid_rowconfigure(1, weight=1)
        self.log_frame.grid_columnconfigure(0, weight=1)

        self.lbl_log_title = ctk.CTkLabel(self.log_frame, text="Nhật ký hoạt động (Real-time Logs):", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_log_title.grid(row=0, column=0, padx=10, pady=(5, 0), sticky="w")

        self.textbox_log = ctk.CTkTextbox(self.log_frame, state="disabled", font=ctk.CTkFont(family="Courier", size=12))
        self.textbox_log.grid(row=1, column=0, padx=10, pady=(5, 10), sticky="nsew")

        # Đọc dữ liệu tài khoản và thiết bị khởi đầu
        self.load_accounts_to_ui()
        self.scan_devices()

        # Bắt đầu vòng lặp định kỳ đọc log queue để hiển thị lên GUI
        self.update_logs_gui()

    # ==========================================
    # LOGIC CHỨC NĂNG & THAO TÁC TRÊN GUI
    # ==========================================
    
    def log_to_queue(self, text):
        """Hàm callback nhận log từ AutoBot thread và đẩy vào queue"""
        self.log_queue.put(text)

    def update_logs_gui(self):
        """Hàm chạy trên luồng GUI chính, định kỳ đọc log queue và chèn vào textbox"""
        try:
            while True:
                msg = self.log_queue.get_nowait()
                # Chèn tin nhắn vào textbox
                self.textbox_log.configure(state="normal")
                self.textbox_log.insert("end", f"{msg}\n")
                self.textbox_log.configure(state="disabled")
                self.textbox_log.see("end")
                self.log_queue.task_done()
        except queue.Empty:
            pass
        # Lặp lại sau mỗi 100ms
        self.after(100, self.update_logs_gui)

    def change_appearance_mode(self, new_appearance_mode: str):
        ctk.set_appearance_mode(new_appearance_mode)

    def load_accounts_to_ui(self):
        """Đọc danh sách tài khoản từ accounts.txt hiển thị lên Textbox"""
        self.textbox_accs.delete("1.0", "end")
        if os.path.exists(self.account_file):
            with open(self.account_file, "r", encoding="utf-8") as f:
                content = f.read()
                self.textbox_accs.insert("1.0", content)
        else:
            self.textbox_accs.insert("1.0", "# Nhập tài khoản theo định dạng:\n# taikhoan1|matkhau1\n# taikhoan2|matkhau2")

    def save_accounts_from_ui(self):
        """Lưu lại danh sách tài khoản từ Textbox vào file accounts.txt"""
        content = self.textbox_accs.get("1.0", "end").strip()
        with open(self.account_file, "w", encoding="utf-8") as f:
            f.write(content)
        self.log_to_queue("[Hệ thống] Đã lưu danh sách tài khoản mới vào file accounts.txt")

    def add_account(self):
        """Thêm nhanh tài khoản mới vào list"""
        user = self.entry_user.get().strip()
        pwd = self.entry_pass.get().strip()
        if not user or not pwd:
            self.log_to_queue("[Lỗi] Vui lòng nhập đầy đủ tên tài khoản và mật khẩu.")
            return
        
        # Đọc nội dung hiện tại
        content = self.textbox_accs.get("1.0", "end").strip()
        if content and not content.endswith("\n"):
            content += "\n"
        content += f"{user}|{pwd}"
        
        self.textbox_accs.delete("1.0", "end")
        self.textbox_accs.insert("1.0", content)
        
        # Lưu thẳng vào file
        self.save_accounts_from_ui()
        
        # Reset ô nhập
        self.entry_user.delete(0, "end")
        self.entry_pass.delete(0, "end")

    def browse_adb(self):
        """Mở hộp thoại chọn file adb.exe của MuMu hoặc LDPlayer."""
        path = filedialog.askopenfilename(
            title="Chọn file adb.exe",
            filetypes=[("Executable", "*.exe"), ("All files", "*.*")]
        )
        if path:
            self.entry_adb.delete(0, "end")
            self.entry_adb.insert(0, path)
            tool.set_adb_path(path)
            self.scan_devices()

    def scan_devices(self):
        """Quét và tìm các thiết bị ADB đang kết nối (hỗ trợ tự kết nối MuMu Player)"""
        try:
            adb_input = self.entry_adb.get().strip()
            if adb_input:
                tool.set_adb_path(adb_input)

            ports_raw = self.entry_mumu_ports.get().strip()
            custom_ports = [p.strip() for p in ports_raw.split(",") if p.strip()] if ports_raw else None

            devices = tool.get_active_devices(auto_connect_mumu=True, custom_ports=custom_ports)
            if not devices:
                self.lbl_devices.configure(text="Thiết bị ADB đang kết nối: Không tìm thấy giả lập nào!")
                self.devices = []
            else:
                self.lbl_devices.configure(text=f"Thiết bị ADB đang kết nối ({len(devices)}): {', '.join(devices)}")
                self.devices = devices
                self.log_queue.put(f"[Hệ thống] Phát hiện {len(devices)} thiết bị ADB: {devices}")
        except Exception as e:
            self.lbl_devices.configure(text="Thiết bị ADB đang kết nối: Lỗi gọi lệnh adb.exe")
            self.devices = []
            self.log_queue.put(f"[Hệ thống Lỗi] Không tìm thấy ADB tại '{tool.ADB}' hoặc ADB bị lỗi: {e}")

    # ==========================================
    # CÁC HÀM ĐIỀU KHIỂN CHẠY BOT (WORKER THREAD)
    # ==========================================

    def start_bot(self):
        """Khởi chạy các luồng bot cho từng thiết bị"""
        if hasattr(self, 'devices') and not self.devices:
            self.log_to_queue("[Hệ thống] Lỗi: Không thể chạy bot vì không phát hiện giả lập nào đang bật ADB.")
            return

        # Lưu tài khoản từ UI sang file
        self.save_accounts_from_ui()

        # Nạp tài khoản vào hàng đợi chạy bot
        self.acc_queue = queue.Queue()
        acc_count = 0
        if os.path.exists(self.account_file):
            with open(self.account_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split('|')
                    if len(parts) == 2:
                        self.acc_queue.put((parts[0], parts[1]))
                        acc_count += 1

        if acc_count == 0:
            self.log_to_queue("[Hệ thống] Lỗi: File accounts.txt trống hoặc sai cấu trúc (taikhoan|matkhau).")
            return

        self.log_to_queue(f"[Hệ thống] Đang khởi chạy bot với {acc_count} tài khoản trên {len(self.devices)} giả lập...")

        # Nạp lại code mới nhất từ tool.py (tránh phải tắt mở lại GUI sau mỗi lần sửa code)
        importlib.reload(tool)
        adb_input = self.entry_adb.get().strip()
        if adb_input:
            tool.set_adb_path(adb_input)

        # Reset cờ điều khiển
        tool.STOP_BOT = False
        tool.PAUSE_BOT = False

        # Thu thập cấu hình tham số động từ GUI
        try:
            config = {
                "threshold_normal": float(self.entry_th_norm.get().strip()),
                "threshold_thoat": float(self.entry_th_thoat.get().strip()),
                "x_thoat": int(self.entry_x_thoat.get().strip()),
                "y_thoat": int(self.entry_y_thoat.get().strip())
            }
        except ValueError:
            self.log_to_queue("[Hệ thống] Cảnh báo: Định dạng cấu hình bị sai số thực/số nguyên. Sử dụng cấu hình mặc định.")
            config = {
                "threshold_normal": 0.75,
                "threshold_thoat": 0.65,
                "x_thoat": 1072,
                "y_thoat": 536
            }

        # Khởi động thread xử lý cho mỗi giả lập adb
        self.bot_threads = []
        for index, device in enumerate(self.devices):
            t = threading.Thread(
                target=self.bot_worker,
                args=(device, index + 1, self.acc_queue, config),
                daemon=True
            )
            t.start()
            self.bot_threads.append(t)

        self.btn_start.configure(state="disabled")
        self.btn_pause.configure(text="TẠM DỪNG", fg_color="orange")

    def bot_worker(self, device, index, account_queue, config):
        """Worker Thread chạy vòng lặp chính của bot cho từng giả lập"""
        bot = tool.AutoBot(device, index, log_callback=self.log_to_queue, config=config)
        
        while not account_queue.empty() and not tool.STOP_BOT:
            try:
                username, password = account_queue.get_nowait()
            except queue.Empty:
                break
                
            bot.dang_nhap(username, password)
            account_queue.task_done()
            
        self.log_to_queue(f"[TAB {index} - {device}] Luồng hoàn thành công việc hoặc đã bị dừng.")
        
        # Nếu tất cả các thread đã dừng, bật lại nút Bắt đầu trên GUI
        all_done = True
        for t in self.bot_threads:
            if t.is_alive() and t != threading.current_thread():
                all_done = False
                break
        if all_done:
            self.after(100, lambda: self.btn_start.configure(state="normal"))

    def pause_bot(self):
        """Tạm dừng hoặc tiếp tục chạy bot"""
        if tool.PAUSE_BOT:
            tool.PAUSE_BOT = False
            self.btn_pause.configure(text="TẠM DỪNG", fg_color="orange")
            self.log_to_queue("[Hệ thống] Tiếp tục chạy bot...")
        else:
            tool.PAUSE_BOT = True
            self.btn_pause.configure(text="TIẾP TỤC", fg_color="blue")
            self.log_to_queue("[Hệ thống] Đang tạm dừng bot (các tiến trình sẽ treo ở hành động tiếp theo)...")

    def stop_bot(self):
        """Dừng hoàn toàn hoạt động của bot"""
        tool.STOP_BOT = True
        tool.PAUSE_BOT = False
        self.log_to_queue("[Hệ thống] Đang yêu cầu dừng bot lập tức...")
        self.btn_start.configure(state="normal")
        self.btn_pause.configure(text="TẠM DỪNG", fg_color="orange")

if __name__ == "__main__":
    app = App()
    app.mainloop()
