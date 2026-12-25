#!/usr/bin/env python
# -*- coding: utf-8 -*-
import threading
import time
import traceback
import queue
import cv2
import numpy as np
from minio import Minio
from minio.error import S3Error
import os
import uuid
from datetime import datetime
from ultralytics import YOLO

# ====================== 配置项 ======================
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "127.0.0.1:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "replace-with-minio-access-key")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "replace-with-minio-secret-key")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "anquanmao")

MODEL_PATH = os.getenv(
    "MODEL_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "weight", "best2.pt"),
)
DETECT_CONF = 0.5
CLASS_NO_HAT = 1  # 未佩戴安全帽类别
CLASS_WITH_HAT = 0  # 佩戴安全帽类别（0是戴安全帽）
MAX_WAIT_TIME = 20  # 最大监听5分钟（设为0表示无限监听）
NUM_WORKERS = 3  # 并行推理线程数
SAMPLE_INTERVAL = 0.3  # 每0.3秒抽一帧
# ===================================================

minio_client = Minio(
    endpoint=MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

model = YOLO(MODEL_PATH)

# 全局控制
stop_event = threading.Event()
result_queue = queue.Queue()


def upload_image_to_minio(image: np.ndarray) -> str:
    """上传截图到 MinIO"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_id = str(uuid.uuid4())[:8]
    filename = f"no_hat_{timestamp}_{random_id}.jpg"

    cv2.imwrite(filename, image)

    try:
        minio_client.fput_object(
            bucket_name=MINIO_BUCKET,
            object_name=filename,
            file_path=filename,
            content_type="image/jpeg"
        )
        image_url = f"http://{MINIO_ENDPOINT}/{MINIO_BUCKET}/{filename}"
        print(f"✅ 未佩戴安全帽截图已上传: {image_url}")
        return image_url

    except S3Error as e:
        print(f"❌ MinIO 上传失败: {str(e)}")
        return ""
    finally:
        if os.path.exists(filename):
            os.remove(filename)


def inference_worker(frame_queue: queue.Queue, result_list: list):
    """后台推理线程：持续从队列取帧检测"""
    while not stop_event.is_set():
        try:
            frame, timestamp = frame_queue.get(timeout=1)
        except queue.Empty:
            continue

        try:
            # YOLO 推理：检测所有类别（戴安全帽 + 未戴安全帽）
            results = model(frame, conf=DETECT_CONF, verbose=False)

            for r in results:
                if len(r.boxes) == 0:
                    continue

                # 检查是否有未佩戴安全帽的行为
                has_violation = False
                for box in r.boxes:
                    cls = int(box.cls[0])
                    if cls == CLASS_NO_HAT:
                        has_violation = True
                        break

                # 只要有违规行为，就截图上传
                if has_violation:
                    # 画框：标注所有检测到的人员（无论是否戴安全帽）
                    annotated_frame = r.plot()
                    image_url = upload_image_to_minio(annotated_frame)

                    # 统计人数
                    no_hat_count = sum(1 for box in r.boxes if int(box.cls[0]) == CLASS_NO_HAT)
                    with_hat_count = sum(1 for box in r.boxes if int(box.cls[0]) == CLASS_WITH_HAT)

                    result_list.append({
                        "image_url": image_url,
                        "timestamp": timestamp,
                        "no_hat_count": no_hat_count,
                        "with_hat_count": with_hat_count,
                        "total_count": len(r.boxes)
                    })
                    print(f"⚠️  检测到违规：{no_hat_count}人未戴安全帽，{with_hat_count}人戴安全帽")

        except Exception as e:
            print(f"推理异常: {str(e)}")
            continue


def Safety(data):
    """
    视频流安全帽检测（多线程加速版）
    data: {"url": "rtsp://..."}
    持续监控，检测到未佩戴安全帽行为即截图上传，图片中标注所有人员
    """
    try:
        video_url = data.get("url", "")
        if not video_url:
            return {"msg": "fail", "data": {"image_url": None, "result": "视频流地址不能为空"}}

        print(f"🎥 开始持续监听视频流: {video_url}")

        cap = cv2.VideoCapture(video_url)
        if not cap.isOpened():
            return {"msg": "fail", "data": {"image_url": None, "result": "视频流连接失败"}}

        # 减少缓冲区，降低延迟
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        # 启动推理线程
        frame_queue = queue.Queue(maxsize=NUM_WORKERS * 2)
        violation_results = []  # 存储所有违规记录
        workers = []
        for _ in range(NUM_WORKERS):
            t = threading.Thread(target=inference_worker, args=(frame_queue, violation_results))
            t.daemon = True
            t.start()
            workers.append(t)

        start_time = time.time()
        frame_count = 0
        last_violation_count = 0

        while True:
            # 如果设置了超时且已超时，则退出
            if MAX_WAIT_TIME > 0 and (time.time() - start_time) > MAX_WAIT_TIME:
                print(f"⏰ 已达到最大监听时间 {MAX_WAIT_TIME} 秒")
                break

            ret, frame = cap.read()
            if not ret:
                print("⚠️  视频流读取失败，尝试重连...")
                cap.release()
                time.sleep(1)
                cap = cv2.VideoCapture(video_url)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                continue

            frame_count += 1

            # 按间隔抽帧送入推理队列
            if frame_count % max(1, int(30 * SAMPLE_INTERVAL)) == 0:
                try:
                    frame_queue.put_nowait((frame.copy(), datetime.now()))
                except queue.Full:
                    try:
                        frame_queue.get_nowait()
                        frame_queue.put_nowait((frame.copy(), datetime.now()))
                    except:
                        pass

            # 检查是否有新的违规记录
            if len(violation_results) > last_violation_count:
                # 返回最新的违规记录
                latest_result = violation_results[-1]
                last_violation_count = len(violation_results)

                return {
                    "msg": "success",
                    "data": {
                        "image_url": latest_result["image_url"],
                        "result": f"检测到违规：{latest_result['no_hat_count']}人未戴安全帽，{latest_result['with_hat_count']}人戴安全帽，共{latest_result['total_count']}人",
                        "violation_count": latest_result["no_hat_count"],
                        "total_persons": latest_result["total_count"]
                    }
                }

            time.sleep(0.01)

        # 清理资源
        stop_event.set()
        cap.release()
        for t in workers:
            t.join(timeout=2)

        # 如果没有检测到违规
        if len(violation_results) == 0:
            return {
                "msg": "success",
                "data": {
                    "image_url": None,
                    "result": f"监听{MAX_WAIT_TIME if MAX_WAIT_TIME > 0 else '期间'}内未检测到未佩戴安全帽行为"
                }
            }
        else:
            # 返回最后一次违规记录
            latest_result = violation_results[-1]
            return {
                "msg": "success",
                "data": {
                    "image_url": latest_result["image_url"],
                    "result": f"检测到违规：{latest_result['no_hat_count']}人未戴安全帽，{latest_result['with_hat_count']}人戴安全帽，共{latest_result['total_count']}人",
                    "violation_count": latest_result["no_hat_count"],
                    "total_persons": latest_result["total_count"]
                }
            }

    except Exception as e:
        stop_event.set()
        print(f"🔥 检测异常: {traceback.format_exc()}")
        return {
            "msg": "error",
            "data": {"image_url": None, "result": f"异常: {str(e)}"}
        }
