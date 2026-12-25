import os
import cv2
from ultralytics import YOLO

os.environ["OPENCV_FFMPEG_DEBUG"] = "0"  # 屏蔽 ffmpeg 日志

RTSP_URL = os.getenv("RTSP_URL", "rtsp://user:password@192.0.2.240:554/cam/realmonitor?channel=1&subtype=0")
MODEL_PATH = os.getenv("MODEL_PATH", "./3223005202_Safety_check/weight/best.pt")
CONF_THRESHOLD = 0.5

print("🚀 启动独立测试脚本，按 'q' 退出画面窗口")
model = YOLO(MODEL_PATH)
cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)

if not cap.isOpened():
    print("❌ 摄像头连接失败，请检查 RTSP 地址和网络")
    exit()

while True:
    ret, frame = cap.read()
    if not ret:
        print("⚠️ 丢帧，尝试重新连接...")
        cap.release()
        cap = cv2.VideoCapture(RTSP_URL, cv2.CAP_FFMPEG)
        continue

    results = model(frame, conf=CONF_THRESHOLD, verbose=False)
    annotated = results[0].plot()

    cv2.imshow("Safety Helmet Detection", annotated)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("✅ 测试结束")
