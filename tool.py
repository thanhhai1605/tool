import subprocess
import time
import threading
import queue
import os
import socket
import cv2
import numpy as np
import pytesseract
from pytesseract import Output

# Đường dẫn Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Danh sách đường dẫn ADB phổ biến (MuMu Player & LDPlayer)
COMMON_ADB_PATHS = [
    r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"C:\Program Files\Netease\MuMu Player 12\shell\adb.exe",
    r"D:\Program Files\Netease\MuMuPlayerGlobal-12.0\shell\adb.exe",
    r"D:\Program Files\Netease\MuMu Player 12\shell\adb.exe",
    r"C:\Program Files\Netease\MuMuPlayer\nx_main\adb.exe",
    r"D:\Program Files\Netease\MuMuPlayer\nx_main\adb.exe",
    r"C:\Program Files (x86)\MuMu\emulator\nemu\vmonitor\bin\adb_server.exe",
    r"C:\Program Files\MuMu\emulator\nemu\vmonitor\bin\adb_server.exe",
    r"C:\LDPlayer\LDPlayer9\adb.exe",
    r"D:\LDPlayer\LDPlayer9\adb.exe",
    r"C:\LDPlayer\LDPlayer4.0\adb.exe",
]


def find_adb_path():
    """Tự động tìm file adb.exe (ưu tiên trong thư mục tool, sau đó tới MuMu/LDPlayer)."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_adb_paths = [
        os.path.join(base_dir, "adb", "adb.exe"),
        os.path.join(base_dir, "adb.exe"),
    ]
    for path in local_adb_paths + COMMON_ADB_PATHS:
        if os.path.exists(path):
            return path
    return "adb"


def set_adb_path(path):
    """Cập nhật đường dẫn ADB đang sử dụng."""
    global ADB
    if path and path.strip():
        ADB = path.strip()


# Đường dẫn ADB (tự động nhận diện MuMu / LDPlayer)
ADB = find_adb_path()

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
            if self.screen_img is not None:
                h, w = self.screen_img.shape[:2]
                self._screen_size = (w, h)
                return True
        return False

    def _get_scale(self):
        """Tính tỷ lệ màn hình thực tế so với độ phân giải gốc 1280x720."""
        if not hasattr(self, '_screen_size') or self._screen_size is None:
            self.chup()
        if hasattr(self, '_screen_size') and self._screen_size is not None:
            w, h = self._screen_size
            if w > 0 and h > 0:
                return w / 1280.0, h / 720.0
        return 1.0, 1.0

    def _resize_template(self, img_mau):
        """Scale ảnh mẫu (chụp ở 1280x720) về đúng độ phân giải hiện tại của giả lập."""
        sx, sy = self._get_scale()
        if abs(sx - 1.0) < 0.01 and abs(sy - 1.0) < 0.01:
            return img_mau
        interp = cv2.INTER_AREA if sx < 1.0 else cv2.INTER_LINEAR
        new_w = max(1, int(round(img_mau.shape[1] * sx)))
        new_h = max(1, int(round(img_mau.shape[0] * sy)))
        return cv2.resize(img_mau, (new_w, new_h), interpolation=interp)

    def _scale_xy(self, x, y):
        sx, sy = self._get_scale()
        return int(round(x * sx)), int(round(y * sy))

    def click_base(self, x, y, duration=150):
        """Click tọa độ quy chuẩn 1280x720 (tự scale theo độ phân giải máy)."""
        tx, ty = self._scale_xy(x, y)
        self.click(tx, ty, duration=duration)

    def vuot_base(self, start_x, start_y, end_x, end_y, duration=500):
        """Vuốt tọa độ quy chuẩn 1280x720 (tự scale theo độ phân giải máy)."""
        sx, sy = self._scale_xy(start_x, start_y)
        ex, ey = self._scale_xy(end_x, end_y)
        self.vuot(sx, sy, ex, ey, duration=duration)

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
        img_mau = self._resize_template(img_mau)
            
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

    def tim_vi_tri_anh(self, ten_anh_mau, threshold=None, re_capture=True):
        """Tìm vị trí tâm ảnh mẫu trên màn hình, trả về (center_x, center_y) hoặc None."""
        if threshold is None:
            threshold = self.config.get("threshold_normal", 0.75)

        if re_capture or not hasattr(self, 'screen_img') or self.screen_img is None:
            if not self.chup() or self.screen_img is None:
                return None

        if not os.path.exists(ten_anh_mau):
            return None

        img_mau = cv2.imread(ten_anh_mau)
        if img_mau is None:
            return None
        img_mau = self._resize_template(img_mau)

        result = cv2.matchTemplate(self.screen_img, img_mau, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val >= threshold:
            h, w = img_mau.shape[:2]
            return (max_loc[0] + w // 2, max_loc[1] + h // 2), max_val
        return None

    def tim_anh_xam_da_ty_le(self, ten_anh_mau, threshold=0.60, re_capture=False, scales=(0.92, 1.0, 1.08)):
        """Tìm ảnh mẫu bằng ảnh xám + đa tỷ lệ để tránh sai màu/DPI giữa các máy."""
        if re_capture or not hasattr(self, 'screen_img') or self.screen_img is None:
            if not self.chup() or self.screen_img is None:
                return None, 0.0

        if not os.path.exists(ten_anh_mau):
            return None, 0.0

        tpl_gray = cv2.imread(ten_anh_mau, cv2.IMREAD_GRAYSCALE)
        if tpl_gray is None:
            return None, 0.0

        scr_gray = cv2.cvtColor(self.screen_img, cv2.COLOR_BGR2GRAY)
        sx, sy = self._get_scale()

        best_val = 0.0
        best_center = None
        for ratio in scales:
            nw = max(1, int(round(tpl_gray.shape[1] * sx * ratio)))
            nh = max(1, int(round(tpl_gray.shape[0] * sy * ratio)))
            if nw >= scr_gray.shape[1] or nh >= scr_gray.shape[0]:
                continue
            interp = cv2.INTER_AREA if (sx * ratio) < 1.0 else cv2.INTER_LINEAR
            tpl_resized = cv2.resize(tpl_gray, (nw, nh), interpolation=interp)
            res = cv2.matchTemplate(scr_gray, tpl_resized, cv2.TM_CCOEFF_NORMED)
            _, mv, _, ml = cv2.minMaxLoc(res)
            if mv > best_val:
                best_val = mv
                best_center = (ml[0] + nw // 2, ml[1] + nh // 2)

        if best_val >= threshold and best_center is not None:
            return best_center, best_val

        return None, best_val

    def tim_va_click_chapnhan(self, threshold=0.58, re_capture=False):
        """Tìm nút CHẤP NHẬN bằng ảnh xám + đa tỷ lệ để tránh sai màu/độ sáng giữa các máy."""
        center, best_val = self.tim_anh_xam_da_ty_le("chapnhan.png", threshold=threshold, re_capture=re_capture)
        if center is not None:
            self.log(f"Nhận diện được 'chapnhan.png' (gray khớp: {best_val:.2f}), click toạ độ: {center}")
            self.click(center[0], center[1])
            return True, best_val
        return False, best_val

    def kiem_tra_vung_mau_do(self, x1, y1, x2, y2):
        """Tính tỷ lệ pixel màu đỏ trong vùng [y1:y2, x1:x2] của ảnh màn hình hiện tại."""
        if not hasattr(self, 'screen_img') or self.screen_img is None:
            return 0.0

        img_h, img_w = self.screen_img.shape[:2]
        x1 = max(0, int(x1))
        y1 = max(0, int(y1))
        x2 = min(img_w, int(x2))
        y2 = min(img_h, int(y2))
        if x2 <= x1 or y2 <= y1:
            return 0.0

        roi = self.screen_img[y1:y2, x1:x2]
        if roi.size == 0:
            return 0.0

        b = roi[:, :, 0].astype(np.int16)
        g = roi[:, :, 1].astype(np.int16)
        r = roi[:, :, 2].astype(np.int16)
        bgr_red = (r > 90) & ((r - g) > 30) & ((r - b) > 30)

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        hsv_red = ((hsv[:, :, 0] <= 15) | (hsv[:, :, 0] >= 165)) & (hsv[:, :, 1] >= 70) & (hsv[:, :, 2] >= 60)

        return float(np.mean(bgr_red & hsv_red))

    def kiem_tra_dau_hang_do(self, threshold=0.70, min_red_ratio=0.35, re_capture=True):
        """Kiểm tra nút ĐẦU HÀNG có xuất hiện và đang sáng màu đỏ không.

        Trả về (status, center_pos, match_score, red_ratio), với status thuộc:
        - 'red': thấy nút ĐẦU HÀNG và vùng nút có màu đỏ đạt ngưỡng
        - 'not_red': thấy nút ĐẦU HÀNG nhưng bị mờ/xám (chưa sáng đỏ)
        - 'not_found': không thấy nút ĐẦU HÀNG trên màn hình
        """
        if re_capture or not hasattr(self, 'screen_img') or self.screen_img is None:
            if not self.chup() or self.screen_img is None:
                return "not_found", None, 0.0, 0.0

        if not os.path.exists("dauhang.png"):
            self.log("Không tìm thấy file ảnh mẫu: dauhang.png")
            return "not_found", None, 0.0, 0.0

        img_mau = cv2.imread("dauhang.png")
        if img_mau is None:
            return "not_found", None, 0.0, 0.0
        img_mau = self._resize_template(img_mau)

        result = cv2.matchTemplate(self.screen_img, img_mau, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val < threshold:
            return "not_found", None, float(max_val), 0.0

        h, w = img_mau.shape[:2]
        x1, y1 = max_loc[0], max_loc[1]
        center = (x1 + w // 2, y1 + h // 2)
        red_ratio = self.kiem_tra_vung_mau_do(x1, y1, x1 + w, y1 + h)
        status = "red" if red_ratio >= min_red_ratio else "not_red"
        return status, center, float(max_val), red_ratio

    def tim_hoac_click(self, ten_anh_mau, base_x, base_y, threshold=None, retries=5, wait_between=1.0):
        """Tìm ảnh để click; nếu quá số lần thử vẫn mờ/không khớp thì click theo tọa độ dự phòng."""
        for _ in range(retries):
            if STOP_BOT:
                return False
            if self.tim_va_click_anh(ten_anh_mau, threshold=threshold):
                return True
            self.sleep_and_check(wait_between)

        tx, ty = self._scale_xy(base_x, base_y)
        self.log(f"Không nhận diện được '{ten_anh_mau}' sau {retries} lần, click tọa độ dự phòng: ({tx}, {ty})")
        self.click(tx, ty)
        return True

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
        w, h = self._screen_size if hasattr(self, '_screen_size') and self._screen_size else (0, 0)
        if w == 0:
            self._get_scale()
        
        # Click nút 'ĐĂNG NHẬP' ở màn hình ngoài (ưu tiên nhận diện ảnh dang_nhap.png, dự phòng tọa độ)
        if not (os.path.exists("dang_nhap.png") and self.tim_va_click_anh("dang_nhap.png", threshold=0.65)):
            self.click_base(640, 513)
        self.log("Da click nut Dang Nhap o man hinh chinh, cho 2 giay...")
        self.sleep_and_check(2)  # Chờ giao diện giật sang màn hình nhập tài khoản
        
        # Nhập username
        self.click_base(200, 290)
        self.sleep_and_check(0.8)
        subprocess.run([ADB, "-s", self.port, "shell", "input", "text", username])
        self.sleep_and_check(0.5)
        
        # Nhập password
        self.click_base(805, 289)
        self.sleep_and_check(0.8)
        subprocess.run([ADB, "-s", self.port, "shell", "input", "text", password])
        self.sleep_and_check(1)
        
        # Click mũi tên / nút Đăng Nhập để vào game
        self.click_base(1132, 584)
        
        # Chờ game tải vào sảnh rồi bắt đầu từ bước CHƠI
        self.log("Đang chờ game load vào sảnh...")
        self.sleep_and_check(5)
        self.chay_tu_choi(username=username)

    def chay_tu_choi(self, username="Guest"):
        """Bỏ qua đăng nhập, bắt đầu quét thẳng nút CHƠI -> ĐẤU THƯỜNG -> vòng lặp trận."""
        w, h = self._screen_size if hasattr(self, '_screen_size') and self._screen_size else (0, 0)
        if w == 0:
            self._get_scale()

        self.log("Cho hien thi sảnh, quet tim anh choi.png...")
        if self.tim_hoac_click("choi.png", 1036, 601, threshold=0.75, retries=20, wait_between=1.5):
            self.sleep_and_check(1.5)
            # Quét tìm và click "ĐẤU THƯỜNG" (kết hợp tọa độ dự phòng (451, 188) -> (338, 141) trên 960x540)
            self.log("Đang quét tìm và click ĐẤU THƯỜNG (dauthuong.png)...")
            if self.tim_hoac_click("dauthuong.png", 451, 188, threshold=0.65, retries=15, wait_between=1.5):
                self.sleep_and_check(1.5)
                # Vòng lặp trận đấu: batdau -> chapnhan -> nhandien vào game -> đếm ngược 7 phút 30 giây -> bước tiếp theo
                while True:
                    if STOP_BOT:
                        break

                    # Quét tìm và click nút "BẮT ĐẦU" (kết hợp tọa độ dự phòng (1027, 595) -> (770, 446) trên 960x540)
                    self.log("Đang quét tìm và click ảnh batdau.png...")
                    if self.tim_hoac_click("batdau.png", 1027, 595, threshold=0.75, retries=15, wait_between=1.5):
                        self.sleep_and_check(1.0)

                        # 1. Vòng lặp chờ tìm trận, click Chấp Nhận và chờ vào trong trận (nhận diện nhandien.png)
                        self.log("Đang chờ tìm trận và load vào game (quét chapnhan.png ảnh xám + đa tỷ lệ, dự phòng mỗi ~3s -> chờ nhandien.png)...")
                        da_vao_tran = False
                        miss_chapnhan = 0
                        scan_count = 0
                        for _ in range(300):  # Chờ tối đa 5 phút
                            if STOP_BOT:
                                break
                            if not self.chup() or self.screen_img is None:
                                self.sleep_and_check(0.8)
                                continue

                            scan_count += 1

                            # a. Kiểm tra đã vào trong trận chưa (ưu tiên nhandien.png, dự phòng muaxp.png — đều dùng ảnh xám + đa tỷ lệ)
                            nd_pos, nd_score = self.tim_anh_xam_da_ty_le("nhandien.png", threshold=0.62, re_capture=False)
                            if nd_pos is not None:
                                self.log(f"Đã nhận diện vào trong game! (nhandien.png khớp: {nd_score:.2f})")
                                da_vao_tran = True
                                break

                            xp_pos_check, xp_score = self.tim_anh_xam_da_ty_le("muaxp.png", threshold=0.65, re_capture=False)
                            if xp_pos_check is not None:
                                self.log(f"Đã nhận diện vào trong game qua nút Mua XP! (muaxp.png khớp: {xp_score:.2f})")
                                da_vao_tran = True
                                break

                            # b. Chưa vào game — quét chapnhan.png (ảnh xám + đa tỷ lệ), nếu chưa khớp sau ~3s thì bấm dự phòng 1 lần để kịp cửa sổ 4-5s
                            ok_cn, cn_score = self.tim_va_click_chapnhan(threshold=0.58, re_capture=False)
                            if ok_cn:
                                miss_chapnhan = 0
                                self.sleep_and_check(2.0)
                            else:
                                miss_chapnhan += 1
                                if scan_count % 5 == 0:
                                    self.log(f"[DEBUG] Đang tìm chapnhan={cn_score:.2f}/0.58 | nhandien={nd_score:.2f}/0.62 | muaxp={xp_score:.2f}/0.65")
                                if miss_chapnhan >= 3:
                                    self.click_base(645, 552)
                                    miss_chapnhan = 0
                                    self.sleep_and_check(1.0)
                                else:
                                    self.sleep_and_check(0.8)

                        if da_vao_tran and not STOP_BOT:
                            # 2. Đếm ngược 7 phút 30 giây (450 giây)
                            total_seconds = 7 * 60 + 30
                            self.log("Bắt đầu đếm ngược 7 phút 30 giây (450 giây)...")
                            remaining = total_seconds
                            while remaining > 0 and not STOP_BOT:
                                mins, secs = divmod(remaining, 60)
                                self.log(f"Đếm ngược trong trận: còn {mins:02d}:{secs:02d}...")
                                step = min(30, remaining)
                                self.sleep_and_check(step)
                                remaining -= step

                            if not STOP_BOT:
                                self.log("Đã hết 7 phút 30 giây đếm ngược! Click 3 tọa độ (mỗi điểm 2 lần) trước khi Mua XP...")
                                # 3. Click lần lượt 3 điểm #1, #2, #3 (mỗi điểm 2 lần) trước khi Mua XP
                                # Quy chuẩn 1280x720: (373, 143), (577, 139), (784, 149) -> trên 960x540: (280, 107), (433, 104), (588, 112)
                                cac_diem_truoc_xp = [(373, 143), (577, 139), (784, 149)]
                                for idx, (bx, by) in enumerate(cac_diem_truoc_xp, start=1):
                                    if STOP_BOT:
                                        break
                                    tx, ty = self._scale_xy(bx, by)
                                    for lan in range(1, 3):
                                        if STOP_BOT:
                                            break
                                        self.log(f"Click điểm trước XP #{idx} lần {lan}/2 tại ({tx}, {ty})...")
                                        self.click(tx, ty)
                                        self.sleep_and_check(0.2)
                                    self.sleep_and_check(0.3)

                            if not STOP_BOT:
                                self.log("Thực hiện Mua XP 20 lần...")
                                # 4. Tìm nút Mua XP (muaxp.png) lâu hơn khi lag, không thấy mới dùng tọa độ dự phòng (76, 643) -> (57, 482) trên 960x540
                                xp_pos = None
                                for _ in range(8):
                                    if STOP_BOT:
                                        break
                                    found = self.tim_vi_tri_anh("muaxp.png", threshold=0.65)
                                    if found:
                                        xp_pos, score = found
                                        self.log(f"Nhận diện được muaxp.png (độ khớp: {score:.2f}) tại {xp_pos}")
                                        break
                                    self.sleep_and_check(1.0)

                                if xp_pos is None:
                                    xp_pos = self._scale_xy(76, 643)
                                    self.log(f"Không nhận diện được muaxp.png, dùng tọa độ dự phòng: {xp_pos}")

                                for lan in range(1, 21):
                                    if STOP_BOT:
                                        break
                                    self.click(xp_pos[0], xp_pos[1])
                                    self.log(f"Đã click Mua XP lần {lan}/20 tại {xp_pos}")
                                    self.sleep_and_check(0.2)

                                # 5. Click lần lượt 3 điểm #1, #2, #3 sau khi Mua XP 20 lần
                                if not STOP_BOT:
                                    cac_diem = [(589, 480), (696, 480), (647, 453)]
                                    for idx, (bx, by) in enumerate(cac_diem, start=1):
                                        if STOP_BOT:
                                            break
                                        tx, ty = self._scale_xy(bx, by)
                                        self.log(f"Click điểm #{idx} tại ({tx}, {ty})...")
                                        self.click(tx, ty)
                                        self.sleep_and_check(0.5)

                                # 6. Mở Cài đặt -> phải thấy nút ĐẦU HÀNG màu đỏ mới click, chưa đỏ thì đứng đợi nó sáng
                                da_dau_hang = False
                                da_ket_thuc_som = False
                                if not STOP_BOT:
                                    self.log("Đang mở Cài đặt và đợi nút ĐẦU HÀNG sáng màu đỏ...")
                                    wait_red_count = 0
                                    not_found_count = 0
                                    while not STOP_BOT:
                                        if not self.chup() or self.screen_img is None:
                                            self.sleep_and_check(0.5)
                                            continue

                                        status, dh_pos, score, red_ratio = self.kiem_tra_dau_hang_do(
                                            threshold=0.70,
                                            min_red_ratio=0.35,
                                            re_capture=False,
                                        )

                                        if status == "red":
                                            self.log(
                                                f"Phát hiện nút ĐẦU HÀNG màu đỏ (khớp: {score:.2f}, tỷ lệ đỏ: {red_ratio:.2f}), click tại {dh_pos}!"
                                            )
                                            self.click(dh_pos[0], dh_pos[1])
                                            da_dau_hang = True
                                            self.sleep_and_check(1.0)
                                            break

                                        if status == "not_red":
                                            not_found_count = 0
                                            wait_red_count += 1
                                            if wait_red_count == 1 or wait_red_count % 10 == 0:
                                                self.log(
                                                    f"Nút ĐẦU HÀNG chưa sáng màu đỏ (khớp: {score:.2f}, tỷ lệ đỏ: {red_ratio:.2f}), đứng đợi..."
                                                )
                                            self.sleep_and_check(1.5)
                                            continue

                                        # Chưa thấy nút Đầu hàng -> kiểm tra xem trận đã hiện CHƠI LẠI chưa
                                        if self.tim_vi_tri_anh("choilai.png", threshold=0.70, re_capture=False):
                                            self.log("Phát hiện nút CHƠI LẠI trong lúc đợi Đầu hàng, bỏ qua bước đầu hàng...")
                                            da_ket_thuc_som = True
                                            break

                                        # Chưa mở Cài đặt -> bấm nút Cài đặt (caidat.png / dự phòng (1080, 44))
                                        not_found_count += 1
                                        found_cd = self.tim_vi_tri_anh("caidat.png", threshold=0.75, re_capture=False)
                                        if found_cd:
                                            cd_pos, cd_score = found_cd
                                            self.log(f"Nhận diện được caidat.png (độ khớp: {cd_score:.2f}), click mở Cài đặt tại {cd_pos}...")
                                            self.click(cd_pos[0], cd_pos[1])
                                            self.sleep_and_check(1.0)
                                        elif not_found_count >= 6:
                                            cd_fallback = self._scale_xy(1080, 44)
                                            self.log(f"Chưa thấy bảng Cài đặt, thử click tọa độ dự phòng {cd_fallback}...")
                                            self.click(cd_fallback[0], cd_fallback[1])
                                            not_found_count = 0
                                            self.sleep_and_check(1.5)
                                        else:
                                            self.sleep_and_check(1.0)

                                # 7. Click nút dấu tích ✓ xác nhận đầu hàng (xacnhan.png / dự phòng (735, 424) -> (551, 318) trên 960x540)
                                if da_dau_hang and not da_ket_thuc_som and not STOP_BOT:
                                    self.log("Đang tìm và click nút dấu tích xác nhận (xacnhan.png)...")
                                    self.tim_hoac_click("xacnhan.png", 735, 424, threshold=0.75, retries=10, wait_between=1.0)
                                    self.sleep_and_check(2.0)

                                # 8. Đợi cho tới khi xuất hiện chữ "CHƠI LẠI" (choilai.png) mới thao tác tiếp
                                if not STOP_BOT:
                                    self.log("Đang đợi xuất hiện nút CHƠI LẠI (choilai.png)...")
                                    wait_count = 0
                                    while not STOP_BOT:
                                        found_cl = self.tim_vi_tri_anh("choilai.png", threshold=0.70)
                                        if found_cl:
                                            cl_pos, score = found_cl
                                            self.log(f"Đã phát hiện CHƠI LẠI (độ khớp: {score:.2f}), click tại {cl_pos}!")
                                            self.click(cl_pos[0], cl_pos[1])
                                            self.sleep_and_check(1.5)
                                            break
                                        wait_count += 1
                                        if wait_count % 10 == 0:
                                            self.log("Vẫn đang đợi nút CHƠI LẠI xuất hiện...")
                                        self.sleep_and_check(1.0)

                                self.log("Hoàn thành 1 trận! Quay lại bước BẮT ĐẦU cho trận tiếp theo...")
                                self.sleep_and_check(1.5)
                    self.sleep_and_check(1)
        
        self.log(f"Da hoan thanh chuoi khoi tao cho tai khoan: {username}")

def _is_port_open(host, port, timeout=0.05):
    """Kiểm tra nhanh xem cổng TCP local có đang lắng nghe không."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            return sock.connect_ex((host, port)) == 0
    except OSError:
        return False


def connect_mumu_devices(max_tabs=30, custom_ports=None):
    """Tự động dò và kết nối ADB tới các tab MuMu Player (16384, 16416,... hoặc 7555)."""
    if custom_ports:
        ports_to_check = []
        for item in custom_ports:
            try:
                ports_to_check.append(int(str(item).strip()))
            except ValueError:
                continue
    else:
        # MuMu 12 dùng port bắt đầu từ 16384, mỗi tab tăng 32
        ports_to_check = [16384 + 32 * i for i in range(max_tabs)]

    connected = []
    for port in ports_to_check:
        if _is_port_open("127.0.0.1", port):
            target = f"127.0.0.1:{port}"
            try:
                subprocess.run(
                    [ADB, "connect", target],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                connected.append(target)
            except Exception:
                pass

    # Chỉ thử cổng 7555 (MuMu 6/9) nếu không tìm thấy cổng MuMu 12 nào để tránh trùng 1 tab thành 2
    if not custom_ports and not connected and _is_port_open("127.0.0.1", 7555):
        target = "127.0.0.1:7555"
        try:
            subprocess.run([ADB, "connect", target], capture_output=True, text=True, timeout=3)
            connected.append(target)
        except Exception:
            pass

    return connected


def _read_adb_devices():
    result = subprocess.run([ADB, "devices"], capture_output=True, text=True)
    devices = []
    for line in result.stdout.strip().split('\n')[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == 'device':
            devices.append(parts[0])
    return devices


def get_active_devices(auto_connect_mumu=True, custom_ports=None, max_tabs=30):
    if custom_ports:
        connect_mumu_devices(max_tabs=max_tabs, custom_ports=custom_ports)
        return _read_adb_devices()

    if auto_connect_mumu:
        connect_mumu_devices(max_tabs=max_tabs)

    devices = _read_adb_devices()
    # Nếu MuMu 12 đã kết nối qua 127.0.0.1:16384+ thì loại bỏ bản trùng emulator-5554+ của chính tab đó
    duplicates = set()
    for i in range(max_tabs):
        mumu_port = f"127.0.0.1:{16384 + 32 * i}"
        emu_id = f"emulator-{5554 + 2 * i}"
        if mumu_port in devices and emu_id in devices:
            duplicates.add(emu_id)

    return [d for d in devices if d not in duplicates]

def worker(device, index, account_queue=None):
    bot = AutoBot(device, index)
    bot.chay_tu_choi()

if __name__ == "__main__":
    # Bỏ qua đăng nhập, chạy thẳng từ bước quét CHƠI trên tất cả các tab đang bật
    devices = get_active_devices()
    if not devices:
        print("[-] Không tìm thấy thiết bị / giả lập nào đang bật ADB.")
    else:
        print(f"[*] Tìm thấy {len(devices)} thiết bị: {devices}")
        threads = []

        for index, device in enumerate(devices):
            t = threading.Thread(target=worker, args=(device, index + 1))
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        print("[*] Đã hoàn thành gửi lệnh trên tất cả các tab.")
