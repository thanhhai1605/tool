import cv2
import numpy as np
import subprocess
from tool import ADB, get_active_devices

WIN_NAME = "Bang Toa Do MuMu (Click trai: Lay toa do | R: Chup lai | ESC: Thoat)"
base_img = None
display_img = None
clicked_points = []


def chup_lai(port):
    result = subprocess.run([ADB, "-s", port, "exec-out", "screencap", "-p"], capture_output=True)
    if not result.stdout:
        return None
    image_array = np.frombuffer(result.stdout, dtype=np.uint8)
    return cv2.imdecode(image_array, cv2.IMREAD_COLOR)


def render_overlay(mouse_x=-1, mouse_y=-1):
    global display_img
    if base_img is None:
        return
    img = base_img.copy()
    h, w = img.shape[:2]

    # Vẽ lại các điểm đã click
    for idx, (px, py) in enumerate(clicked_points, start=1):
        cv2.circle(img, (px, py), 5, (0, 0, 255), -1)
        cv2.putText(img, f"#{idx} ({px},{py})", (px + 8, max(18, py - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)

    # Vẽ đường ngắm theo con trỏ chuột
    if 0 <= mouse_x < w and 0 <= mouse_y < h:
        cv2.line(img, (mouse_x, 0), (mouse_x, h), (0, 255, 0), 1)
        cv2.line(img, (0, mouse_y), (w, mouse_y), (0, 255, 0), 1)
        label = f"X={mouse_x}, Y={mouse_y}"
        tx = min(mouse_x + 10, w - 130)
        ty = max(mouse_y - 10, 20)
        cv2.rectangle(img, (tx - 3, ty - 14), (tx + 125, ty + 4), (0, 0, 0), -1)
        cv2.putText(img, label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 0), 1, cv2.LINE_AA)

    display_img = img
    cv2.imshow(WIN_NAME, display_img)


# Hàm hứng sự kiện chuột
def click_event(event, x, y, flags, param):
    if event == cv2.EVENT_MOUSEMOVE:
        render_overlay(x, y)
    elif event == cv2.EVENT_LBUTTONDOWN:
        clicked_points.append((x, y))
        h, w = base_img.shape[:2]
        bx = int(round(x * 1280.0 / w))
        by = int(round(y * 720.0 / h))
        print(f"[+] #{len(clicked_points)} Toa do man hinh ({w}x{h}): X={x}, Y={y}  |  Quy chuan 1280x720: ({bx}, {by})")
        render_overlay(x, y)


if __name__ == "__main__":
    devices = get_active_devices()
    if not devices:
        print("[-] Không tìm thấy thiết bị / giả lập nào đang bật ADB.")
        exit()

    port = devices[0]
    print(f"[*] Đang lấy ảnh màn hình từ giả lập {port}...")
    base_img = chup_lai(port)

    if base_img is not None:
        print("[*] HƯỚNG DẪN:")
        print("    1. Di chuột lên ảnh để xem tọa độ (X, Y) trực tiếp.")
        print("    2. Click chuột trái vào nút muốn bấm để đánh dấu và in tọa độ.")
        print("    3. Nhấn phím 'R' để chụp lại màn hình MuMu mới nhất.")
        print("    4. Nhấn 'ESC' hoặc 'Q' để thoát.")

        cv2.namedWindow(WIN_NAME, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WIN_NAME, click_event)
        render_overlay()

        while True:
            key = cv2.waitKey(20) & 0xFF
            if key in (27, ord('q'), ord('Q')):
                break
            elif key in (ord('r'), ord('R')):
                new_img = chup_lai(port)
                if new_img is not None:
                    base_img = new_img
                    clicked_points.clear()
                    print("[*] Đã chụp lại màn hình MuMu mới nhất!")
                    render_overlay()

        cv2.destroyAllWindows()
    else:
        print("[-] Lỗi: Không thể chụp màn hình từ ADB.")
