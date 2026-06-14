import cv2
import numpy as np
import subprocess

ADB = r"C:\LDPlayer\LDPlayer9\adb.exe"

def get_active_devices():
    result = subprocess.run([ADB, "devices"], capture_output=True, text=True)
    return [line.split()[0] for line in result.stdout.strip().split('\n')[1:] if 'device' in line]

# Hàm hứng sự kiện click chuột
def click_event(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        print(f"[+] Bạn vừa click vào Toạ độ: X={x}, Y={y}")

if __name__ == "__main__":
    devices = get_active_devices()
    if not devices:
        print("[-] Không tìm thấy thiết bị / giả lập nào đang bật ADB.")
        exit()
    
    port = devices[0]
    print(f"[*] Đang lấy ảnh màn hình từ giả lập {port}...")
    
    # Chụp màn hình qua ADB
    result = subprocess.run([ADB, "-s", port, "exec-out", "screencap", "-p"], capture_output=True)
    if result.stdout:
        image_array = np.frombuffer(result.stdout, dtype=np.uint8)
        img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        
        if img is not None:
            print("[*] HƯỚNG DẪN:")
            print("    1. Click chuột trái vào bức ảnh ở những nơi bạn muốn lấy toạ độ.")
            print("    2. Toạ độ (X, Y) sẽ in ra ở màn hình console này.")
            print("    3. Ấn phím bất kỳ trên bàn phím để tắt cửa sổ.")
            
            # Hiển thị ảnh và gán sự kiện click
            cv2.imshow("Lay Toa Do - Nhan phim bat ky de thoat", img)
            cv2.setMouseCallback("Lay Toa Do - Nhan phim bat ky de thoat", click_event)
            cv2.waitKey(0)
            cv2.destroyAllWindows()
        else:
            print("[-] Lỗi: Không thể decode ảnh từ giả lập.")
    else:
        print("[-] Lỗi: Không thể chụp màn hình từ ADB. (Kiểm tra lại đường dẫn ADB)")
