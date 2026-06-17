import subprocess
import time
import threading
import queue
import os
import cv2
import numpy as np
import pytesseract
from pytesseract import Output

# Đường dẫn Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Đường dẫn ADB
ADB = r"C:\LDPlayer\LDPlayer9\adb.exe"

# Cờ điều khiển Bot
STOP_BOT = False
PAUSE_BOT = False

class AutoBot:
    def __init__(self, port, tab_index, log_callback=None, config=None):
        self.port = port
        self.tab_index = tab_index
        self.log_callback = log_callback
        self.config = {
            "threshold_thoat": 0.65,
            "threshold_normal": 0.75,
            "x_thoat": 1072,
            "y_thoat": 536
        }
        if config:
            self.config.update(config)
    
    def log(self, text):
        full_text = f"[TAB {self.tab_index} - {self.port}] {text}"
        print(full_text)
        if self.log_callback:
            self.log_callback(full_text)

    def chup(self):
        result = subprocess.run([ADB, "-s", self.port, "exec-out", "screencap", "-p"], capture_output=True)
        if result.stdout:
            image_array = np.frombuffer(result.stdout, dtype=np.uint8)
            self.screen_img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
            return True
        return False

    def tim_va_click_anh(self, ten_anh_mau, threshold=None, re_capture=True, double_click=False):
        if threshold is None:
            threshold = self.config.get("threshold_normal", 0.75)
            
        if re_capture or not hasattr(self, 'screen_img') or self.screen_img is None:
            if not self.chup() or self.screen_img is None: 
                return False
            
        if not os.path.exists(ten_anh_mau):
            self.log(f"Không tìm thấy file ảnh mẫu: {ten_anh_mau}")
            return False
            
        img_mau = cv2.imread(ten_anh_mau)
        if img_mau is None: 
            return False
            
        result = cv2.matchTemplate(self.screen_img, img_mau, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
        
        if max_val >= threshold:
            h, w = img_mau.shape[:2]
            center_x = max_loc[0] + w // 2
            center_y = max_loc[1] + h // 2
            self.log(f"Nhận diện được ảnh '{ten_anh_mau}' (Độ khớp: {max_val:.2f}), click toạ độ: ({center_x}, {center_y})")
            self.click(center_x, center_y)
            if double_click:
                self.sleep_and_check(0.1)
                self.log(f"Click đúp lần 2 vào tọa độ: ({center_x}, {center_y})")
                self.click(center_x, center_y)
            return True
        return False

    def tim_va_click_chu_ocr(self, tu_khoa_list):
        if not self.chup() or self.screen_img is None: 
            return False
            
        self.log(f"Đang dùng OCR quét tìm {tu_khoa_list}...")
        # Đổi qua ảnh xám để nhận chữ chuẩn hơn
        gray = cv2.cvtColor(self.screen_img, cv2.COLOR_BGR2GRAY)
        
        try:
            d = pytesseract.image_to_data(gray, output_type=Output.DICT)
            for i in range(len(d['text'])):
                text_found = d['text'][i].strip().upper()
                if len(text_found) < 3: continue
                
                # So sánh với thư viện từ khoá
                for tu_khoa in tu_khoa_list:
                    if tu_khoa in text_found or text_found in tu_khoa:
                        (x, y, w, h) = (d['left'][i], d['top'][i], d['width'][i], d['height'][i])
                        center_x = x + w // 2
                        center_y = y + h // 2
                        self.log(f"Phát hiện chữ '{text_found}', click toạ độ: ({center_x}, {center_y})")
                        self.click(center_x, center_y)
                        return True
        except Exception as e:
            self.log(f"Lỗi Tesseract (Kiểm tra lại đường dẫn cài Tesseract): {e}")
        return False

    def sleep_and_check(self, seconds):
        global STOP_BOT, PAUSE_BOT
        # Chia nhỏ thời gian ngủ ra để check liên tục (cứ mỗi 0.5s)
        steps = int(seconds / 0.5)
        for _ in range(steps):
            if STOP_BOT: return
            while PAUSE_BOT and not STOP_BOT:
                time.sleep(1)
            time.sleep(0.5)
        
        # Ngủ bù phần dư còn lại
        remain = seconds - (steps * 0.5)
        if remain > 0:
            if STOP_BOT: return
            while PAUSE_BOT and not STOP_BOT:
                time.sleep(1)
            time.sleep(remain)

    def click(self, x, y, duration=150):
        # Click dạng vuốt tại chỗ giúp an toàn và ít bị miss thao tác hơn
        subprocess.run([ADB, "-s", self.port, "shell", "input", "swipe", str(x), str(y), str(x), str(y), str(duration)])
        self.sleep_and_check(0.2)

    def vuot(self, start_x, start_y, end_x, end_y, duration=500):
        # Vuốt/kéo từ tọa độ (start_x, start_y) sang (end_x, end_y) trong thời gian duration (ms)
        self.log(f"Thực hiện vuốt: ({start_x}, {start_y}) -> ({end_x}, {end_y}) trong {duration}ms")
        subprocess.run([ADB, "-s", self.port, "shell", "input", "swipe", str(start_x), str(start_y), str(end_x), str(end_y), str(duration)])
        self.sleep_and_check(0.3)

    def nhap_text(self, x, y, text):
        # Bấm 3 lần liên tục (Triple-click) vào ô để chắc chắn bôi đen toàn bộ chuỗi dài (email/user) cũ
        self.click(x, y)
        self.sleep_and_check(0.1)
        self.click(x, y)
        self.sleep_and_check(0.1)
        self.click(x, y)
        self.sleep_and_check(0.3)
        
        # Nhập thẳng text mới, đè mất chữ cũ
        subprocess.run([ADB, "-s", self.port, "shell", "input", "text", text])
        self.sleep_and_check(0.5)

    def dang_nhap(self, username, password):
        self.log(f"Bat dau dang nhap: {username}")
        
        # Click nút 'ĐĂNG NHẬP' ở màn hình ngoài
        self.click(640, 430)
        self.log("Da click nut Dang Nhap o man hinh chinh, cho 2 giay...")
        self.sleep_and_check(2)  # Chờ giao diện giật sang màn hình nhập tài khoản
        
        # Nhập username
        self.click(200, 290)
        self.sleep_and_check(0.8)
        subprocess.run([ADB, "-s", self.port, "shell", "input", "text", username])
        self.sleep_and_check(0.5)
        
        # Nhập password
        self.click(805, 289)
        self.sleep_and_check(0.8)
        subprocess.run([ADB, "-s", self.port, "shell", "input", "text", password])
        self.sleep_and_check(1)
        
        # Click mũi tên / nút Đăng Nhập để vào game
        self.click(1132, 584)
        
        # Chờ game tải (login xong vào sảnh mất khá nhiều thời gian, thiết lập tầm 8-10s)
        self.log(f"Đang chờ game load vào sảnh...")
        self.sleep_and_check(8)  
        
        # Click dấu X để đóng popup chào mừng
        self.log(f"Click dấu X ẩn popup chào mừng...")
        self.click(536, 447)
        self.sleep_and_check(2)
        
        # Click tiếp vào tọa độ X=639, Y=448 theo yêu cầu
        self.log(f"Click tiep vao nut xac nhan (639, 448)...")
        self.click(639, 448)
        self.sleep_and_check(2)
        
        # Vòng lặp cho nhận diện ảnh nút "CHƠI"
        self.log("Cho hien thi sảnh, quet tim anh choi.png...")
        for _ in range(5):  # Thử quét 5 lần nếu game load chậm
            if self.tim_va_click_anh("choi.png", threshold=0.75):
                self.sleep_and_check(0.5)
                # Giữ tại tọa độ X=385, Y=126 rồi vuốt qua trái (X giảm xuống ví dụ 100, Y giữ nguyên 126)
                self.vuot(385, 126, 100, 126, 800)
                self.sleep_and_check(0.5) # Chờ cuộn màn hình xong
                
                # Quét tìm và click nút "THỬ THÁCH CỦA GÀ MÁY"
                self.log("Đang quét tìm và click ảnh gamay.png...")
                for _ in range(5): # Thử quét 5 lần phòng khi game phản hồi chậm
                    if self.tim_va_click_anh("gamay.png", threshold=0.75):
                        self.sleep_and_check(0.5)
                        
                        # Vòng lặp vô chậm: batdau -> chapnhan -> nhandien -> bantuong -> chiendau -> thoat -> choilai -> lặp lại
                        while True:
                            if STOP_BOT: break
                            
                            # Quét tìm và click nút "BẮT ĐẦU"
                            self.log("Đang quét tìm và click ảnh batdau.png...")
                            for _ in range(5): # Thử quét 5 lần
                                if self.tim_va_click_anh("batdau.png", threshold=0.75):
                                    self.sleep_and_check(0.5)
                                    
                                    # 1. Vòng lặp chờ tìm trận, click Chấp Nhận và chờ game load xong (nhận diện nhandien.png)
                                    self.log("Đang chờ tìm trận và load game (quét chapnhan.png / click (645, 552) -> chờ nhandien.png)...")
                                    da_vao_tran = False
                                    for i in range(300): # Chờ tối đa 5 phút
                                        # Chụp ảnh màn hình
                                        if not self.chup() or self.screen_img is None:
                                            self.sleep_and_check(0.5)
                                            continue
                                            
                                        # a. Kiểm tra nhandien.png TRƯỚC — nếu đã vào trận rồi thì không click thêm
                                        img_nd = cv2.imread("nhandien.png")
                                        if img_nd is not None:
                                            res_nd = cv2.matchTemplate(self.screen_img, img_nd, cv2.TM_CCOEFF_NORMED)
                                            _, max_val_nd, _, max_loc_nd = cv2.minMaxLoc(res_nd)
                                            self.log(f"[DEBUG] nhandien.png độ khớp: {max_val_nd:.3f}")
                                            if max_val_nd >= 0.65: # Dùng threshold thấp hơn 0.75 để dễ phát hiện
                                                h_nd, w_nd = img_nd.shape[:2]
                                                cx = max_loc_nd[0] + w_nd // 2
                                                cy = max_loc_nd[1] + h_nd // 2
                                                self.log(f"Đã nhận diện thấy nhandien.png (khớp: {max_val_nd:.2f}), toạ độ: ({cx}, {cy})")                                                 
                                                self.sleep_and_check(0.3)
                                                
                                                # Click vào tọa độ X=234, Y=635 theo yêu cầu
                                                self.log("Click vào tọa độ (234, 635)...")
                                                self.click(234, 635)
                                                self.sleep_and_check(0.5)
                                                da_vao_tran = True
                                                break
                                                
                                        # b. Chưa thấy nhandien — thử click Chapnhan
                                        if self.tim_va_click_anh("chapnhan.png", threshold=0.70, re_capture=False):
                                            self.log("Click chapnhan.png thành công, chờ game phản hồi...")
                                            self.sleep_and_check(1.5) # Chờ game chuyển màn hình
                                        else:
                                            # Click dự phòng tọa độ Chấp nhận X=645, Y=552
                                            self.click(645, 552)
                                            self.sleep_and_check(0.5)
                                            
                                        self.sleep_and_check(0.2)
                                        
                                    # 2. Chờ và click bán tướng (bantuong.png) khi vào trận
                                    self.log("Đang quét tìm và click ảnh bantuong.png...")
                                    for _ in range(60): # Chờ tối đa 2 phút
                                        if self.tim_va_click_anh("bantuong.png", threshold=0.75):
                                            self.sleep_and_check(0.5)
                                            # Bước 1: Quét tìm và click nút "CHIẾN ĐẤU!" (chiendau.png)
                                            self.log("Đang quét tìm và click ảnh chiendau.png...")
                                            for _ in range(30): # Chờ tối đa 1 phút
                                                if self.tim_va_click_anh("chiendau.png", threshold=0.75):
                                                    break
                                                self.sleep_and_check(0.5)
                                                
                                            # Quét doilai.png, nếu thấy thì click (568, 539) rồi mới click chiendau1
                                            self.log("Quét tìm doilai.png sau chiendau...")
                                            for _ in range(30): # Chờ tối đa ~30s
                                                if self.tim_va_click_anh("doilai.png", threshold=0.75):
                                                    self.log("Thấy doilai.png! Click (568, 539)...")
                                                    self.sleep_and_check(0.3)
                                                    self.click(568, 539)
                                                    self.sleep_and_check(0.3)
                                                    break
                                                self.sleep_and_check(0.3)
                                            
                                            # Bước 2: Quét nhanh tìm và click ảnh chiendau1.png
                                            self.log("Đang quét nhanh tìm và click ảnh chiendau1.png...")
                                            for _ in range(15):
                                                if self.tim_va_click_anh("chiendau1.png", threshold=0.75):
                                                    break
                                                self.sleep_and_check(0.1)
                                                
                                            # Quét doilai.png, nếu thấy thì click (568, 539) rồi mới click chiendau2
                                            self.log("Quét tìm doilai.png sau chiendau1...")
                                            for _ in range(30): # Chờ tối đa ~30s
                                                if self.tim_va_click_anh("doilai.png", threshold=0.75):
                                                    self.log("Thấy doilai.png! Click (568, 539)...")
                                                    self.sleep_and_check(0.3)
                                                    self.click(568, 539)
                                                    self.sleep_and_check(0.3)
                                                    break
                                                self.sleep_and_check(0.3)
                                            
                                            # Bước 3: Quét nhanh tìm và click ảnh chiendau2.png
                                            self.log("Đang quét nhanh tìm và click ảnh chiendau2.png...")
                                            for _ in range(15):
                                                if self.tim_va_click_anh("chiendau2.png", threshold=0.75):
                                                    self.sleep_and_check(0.5)
                                                    break
                                                self.sleep_and_check(0.1)
                                            
                                            # Quét tìm và click nút "THOÁT"
                                            self.log("Đang quét tìm và click ảnh thoat.png...")
                                            da_thoat = False
                                            # Thử tìm ảnh thoat.png tối đa trong 8 giây (quét nhanh với interval 0.1s)
                                            start_time = time.time()
                                            while time.time() - start_time < 8:
                                                if self.tim_va_click_anh("thoat.png", threshold=self.config.get("threshold_thoat", 0.65)):
                                                    self.sleep_and_check(2) # Chờ game load ra sảnh
                                                    da_thoat = True
                                                    break
                                                self.sleep_and_check(0.1)
                                                
                                            if not da_thoat:
                                                # Nếu sau 8s không quét được ảnh, thực hiện click dự phòng 1 lần duy nhất
                                                x_t = self.config.get("x_thoat", 1072)
                                                y_t = self.config.get("y_thoat", 536)
                                                self.log(f"Không quét được thoat.png sau 8s, click dự phòng 1 lần vào tọa độ ({x_t}, {y_t})...")
                                                self.click(x_t, y_t)
                                                self.sleep_and_check(2) # Chờ game load ra sảnh
                                                
                                            # Quét tìm và click nút "CHƠI LẠI"
                                            self.log("Đang quét tìm và click ảnh choilai.png...")
                                            for _ in range(30): # Chờ tối đa 1 phút
                                                if self.tim_va_click_anh("choilai.png", threshold=0.75):
                                                    self.sleep_and_check(0.5)
                                                    break
                                                self.sleep_and_check(0.5)
                                            self.log("Hoàn thành 1 vòng! Bắt đầu lại từ batdau.png...")
                                            break # Thoát vòng for bantuong, quay lại while True
                                        self.sleep_and_check(1)
                                    break # Thoát vòng for batdau
                                self.sleep_and_check(1)
                    self.sleep_and_check(1)
                break
            self.sleep_and_check(1)
        
        self.log(f"Da hoan thanh chuoi khoi tao cho tai khoan: {username}")

def get_active_devices():
    result = subprocess.run([ADB, "devices"], capture_output=True, text=True)
    return [line.split()[0] for line in result.stdout.strip().split('\n')[1:] if 'device' in line]

def worker(device, index, account_queue):
    bot = AutoBot(device, index)
    while not account_queue.empty():
        try:
            # Lấy 1 tài khoản từ hàng đợi ra
            username, password = account_queue.get_nowait()
        except queue.Empty:
            break
            
        # Thực hiện đăng nhập
        bot.dang_nhap(username, password)
        account_queue.task_done()

if __name__ == "__main__":
    account_file = "accounts.txt"
    acc_queue = queue.Queue()
    
    # 1. Đọc danh sách tài khoản từ file
    if os.path.exists(account_file):
        with open(account_file, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 2:
                    acc_queue.put((parts[0], parts[1]))
                    
    if acc_queue.empty():
        print(f"[-] Không có tài khoản nào trong '{account_file}'. Vui lòng nhập theo định dạng: taikhoan|matkhau")
        exit()
        
    print(f"[*] Đã tải lên {acc_queue.qsize()} tài khoản cần đăng nhập.")

    # 2. Xử lý chia việc cho các giả lập
    devices = get_active_devices()
    if not devices:
        print("[-] Không tìm thấy thiết bị / giả lập nào đang bật ADB.")
    else:
        print(f"[*] Tìm thấy {len(devices)} thiết bị: {devices}")
        threads = []
        
        # Mở Thread cho mỗi giả lập, các giả lập sẽ tự động bốc acc trong queue ra xử lý
        for index, device in enumerate(devices):
            t = threading.Thread(target=worker, args=(device, index + 1, acc_queue))
            t.start()
            threads.append(t)
        
        # Chờ chạy xong toàn bộ danh sách tài khoản
        for t in threads:
            t.join()
            
        print("[*] Đã hoàn thành gửi lệnh trên tất cả các tab.")
