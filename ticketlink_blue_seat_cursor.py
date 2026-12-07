import time
import math
import platform
import ctypes
from datetime import datetime

import cv2
import mss
import numpy as np
import pyautogui

# Exact target color sampled from the user's 22x22 uploaded swatch:
# RGB = (0, 111, 255), HEX = #006FFF.
# mss returns pixels in BGRA order, so compare BGR = (255, 111, 0).
TARGET_BGR = np.array([255, 111, 0], dtype=np.uint8)

POLL_SECONDS = 0.20
MIN_AREA = 2
MAX_AREA = 2000
MATCH_RADIUS = 10
CURSOR_MOVE_DURATION = 0.12


def alert(message):
    print(f"\\n[{datetime.now():%H:%M:%S}] {message}", flush=True)
    if platform.system() == "Windows":
        try:
            import winsound
            for _ in range(3):
                winsound.Beep(1400, 180)
                time.sleep(0.08)
            ctypes.windll.user32.MessageBoxW(
                0, message, "Ticketlink 정확한 파란색 감지", 0x1000
            )
            return
        except Exception:
            pass
    print("\\a", flush=True)


def get_centers(mask):
    count, _, stats, centers = cv2.connectedComponentsWithStats(mask, 8)
    out = []
    for i in range(1, count):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if MIN_AREA <= area <= MAX_AREA:
            cx, cy = centers[i]
            out.append((float(cx), float(cy), area))
    return out


def near_any(item, previous):
    x, y, _ = item
    return any(math.hypot(x - px, y - py) <= MATCH_RADIUS
               for px, py, _ in previous)


def main():
    print("티켓링크 정확한 파란색 감지 + 커서 이동 도우미")
    print("인식 색상: RGB (0, 111, 255) / HEX #006FFF")
    print("- 이 색상과 정확히 일치하는 픽셀만 감지합니다.")
    print("- 새로고침은 브라우저에서 직접 해주세요.")
    print("- 새 표시 감지 시 커서만 이동하며 클릭은 하지 않습니다.")
    input("\\n좌석 배치도를 띄운 뒤 Enter를 누르세요.")

    with mss.mss() as sct:
        mon = sct.monitors[1]
        screen = np.asarray(sct.grab(mon))[:, :, :3]  # BGRA -> BGR
        screen = cv2.cvtColor(screen, cv2.COLOR_BGR2RGB)
        screen = cv2.cvtColor(screen, cv2.COLOR_RGB2BGR)

        print("좌석 배치도 영역만 드래그하세요. 오른쪽 등급 범례는 제외하세요.")
        x, y, w, h = cv2.selectROI(
            "좌석 배치도 영역 선택 후 Enter", screen,
            showCrosshair=True, fromCenter=False
        )
        cv2.destroyAllWindows()
        if w <= 0 or h <= 0:
            print("영역 선택이 취소되었습니다.")
            return

        roi = {
            "left": int(mon["left"] + x),
            "top": int(mon["top"] + y),
            "width": int(w),
            "height": int(h)
        }

        def read_matches():
            raw = np.asarray(sct.grab(roi))[:, :, :3]  # BGR
            # Strict equality: only exact #006FFF pixels pass.
            mask = cv2.inRange(raw, TARGET_BGR, TARGET_BGR)
            return get_centers(mask)

        print("기준 화면을 읽습니다. 화면을 2초간 그대로 두세요.")
        time.sleep(2)
        known = read_matches()
        print(f"기준 색상 표시 {len(known)}개. 감시 중입니다.")
        print("새로고침 후 #006FFF 좌석 표시가 새로 나타나면 커서를 이동합니다.")
        print("종료: Ctrl+C")

        while True:
            current = read_matches()
            new = [p for p in current if not near_any(p, known)]
            if new:
                new.sort(key=lambda p: p[2], reverse=True)
                chosen = new[0]
                known.extend(new)

                cx, cy, _ = chosen
                screen_x = int(roi["left"] + cx)
                screen_y = int(roi["top"] + cy)

                pyautogui.moveTo(screen_x, screen_y, duration=CURSOR_MOVE_DURATION)
                alert(
                    f"새 #006FFF 좌석 표시 {len(new)}개 감지!\n"
                    f"커서를 감지 좌석으로 이동했습니다.\n"
                    f"화면 좌표: ({screen_x}, {screen_y})\n\n"
                    "좌석을 확인한 뒤 직접 클릭해 주세요."
                )
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\\n감시를 종료했습니다.")
    except Exception as e:
        print(f"오류: {e}")
        input("Enter를 누르면 종료합니다.")
