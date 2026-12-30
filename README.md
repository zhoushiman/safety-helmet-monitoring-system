# 安全帽智能监测与告警系统

**Safety Helmet Monitoring & Alert System** · YOLOv8n 目标检测 × RTSP 视频推理 × PLC 联动告警

面向施工现场安全帽佩戴检查，以 RTSP 视频流为输入，使用 YOLOv8n 识别未佩戴安全帽的目标；发现违规后，通过 Modbus-TCP 写入汇川 PLC 寄存器联动红灯、蜂鸣器，由 pyttsx3 完成离线语音提醒，并将带检测框的违规截图上传 MinIO 留存。

> 公有展示版：保留原始检测、PLC 与语音模块的实现思路，RTSP、MinIO、PLC 等连接配置已改为环境变量；另提供一个零依赖离线回放入口，方便快速查看完整告警流程。

![安全帽智能监测与告警系统架构流程图](docs/architecture.png)

## 原始检测效果

原始模型输出 `no_hat 0.85`，对应未佩戴安全帽。截图背景已脱敏。

![原始检测截图，背景已脱敏](docs/detection_person.png)

### 模型验证集记录

| 类别 | 精确率 P | 召回率 R | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| 全部 | 93.6% | 86.7% | 93.3% | 59.9% |

- 验证集：607 张图像、9925 个标签（原始项目记录）
- 训练设置：YOLOv8n，30 epochs，输入 640×640，batch=16，Kaggle Tesla T4

### 原始实机测试记录

在摄像头视野内安排 1 名未佩戴安全帽人员，原始端到端联动测试记录为：

1. 检出违规 1 人未佩戴安全帽；
2. 红灯点亮、蜂鸣器启动，报警完成后复位；
3. 离线语音播报执行成功；
4. 带框违规截图上传 MinIO 成功。

## 快速体验：离线回放

需要 Python 3.10+，无需安装第三方包，也不需要 RTSP 摄像头、PLC 或 MinIO。

```powershell
python demo\demo_server.py
```

打开 <http://127.0.0.1:18090>，页面会自动播放一次告警流程，也可以点击“重新播放告警链路”。回放依次展示：

- 原始检测截图的 `no_hat 0.85` 标注；
- 根据原始实机测试记录回放的四个阶段：违规检测 → 声光报警 → 语音提醒 → 证据留存；
- 页面明确标注“离线回放演示 · 不连接现场硬件”。

![离线回放演示截图](docs/demo-desktop.png)

## 主要实现

- **RTSP 视频接入**：`Safety(data)` 接收 `{"url": "rtsp://..."}`，用 `cv2.VideoCapture` 读取视频帧；当前推理入口以单轮监听为边界，每次最多监听 20 秒，检出违规后返回最新记录，供后续告警编排使用。
- **抽帧与并行推理**：主线程按采样间隔取帧放入队列，3 个工作线程并行调用 YOLOv8n；队列满时丢弃旧帧，避免任务堆积。
- **违规判定**：`with_hat` 对应类别 0，`no_hat` 对应类别 1；统计未佩戴人数并生成告警描述。
- **画框与证据留存**：对违规帧调用 `results.plot()` 生成带检测框的截图并上传 MinIO，返回截图地址。
- **声光与语音联动**：`test.py` 编排 PLC 与语音组件；通过 Modbus-TCP 写保持寄存器 D2502 控制红灯、D2503 控制蜂鸣器；语音内容为“警告：检测到未佩戴安全帽，请立即佩戴”。

### 模型文件与类别

`best2.pt` 是 `operations.py` 当前加载的权重（30 epochs、imgsz 640、batch 16，约 6.2 MB）；实际类别名为 `{0: "with_hat", 1: "no_hat"}`。原目录中的早期模型 `best.pt`（300 epochs、imgsz 960，约 22.6 MB）也保留作记录，当前推理不引用它。原始基础权重 `yolov8n.pt`、标注数据集、原始图片/XML 与 Nacos 配置未上传。

## 公开环境验证

- **离线回放**：4 项测试通过，覆盖 `/api/health`、页面标题与回放声明、脱敏检测截图服务、四步告警前端脚本。
- **浏览器实测**：页面标题正确，截图资源加载成功，4 个告警步骤完成，1440 px 宽度下无横向溢出，控制台无报错。
- **真实模型推理**：原始 `best2.pt` 在 CPU 上加载，验证图片中检出 `with_hat 0.8714`、`no_hat 0.8160`，规则判定 `violation=true`；该验证图片未上传。
- **模块可用性**：脱敏后的 `Safety_check/operations.py` 可导入，类别映射与线程参数为 `NUM_WORKERS=3`、`SAMPLE_INTERVAL=0.3`；语音模块可导入且 `bytes_to_hex(b"OK")` 返回 `4F4B`，空文本校验返回 error。
- **静态检查**：全部公开 Python 文件通过语法解析；内网地址、RTSP 密码与 MinIO 硬编码密钥已清理。

```powershell
python -m unittest discover -s tests -v
```

## 可选：用原始权重处理单张图片

只体验离线回放不需要这一步。加载真实 YOLOv8n 需要 PyTorch、Ultralytics 等，CPU 环境即可运行：

```powershell
pip install -r requirements.txt
python demo\infer_image.py --source 你的图片.jpg --output 标注结果.jpg
```

脚本默认加载仓库原始 `best2.pt`，输出每类目标、置信度、框坐标及 `violation` 布尔结果，不需要 RTSP、PLC、MinIO 或联网。

## 复现完整硬件链路

原始 `test.py` 与组件服务需要以下外部环境：

- RTSP 摄像头；地址与密码仅通过本地 `.env` 或环境变量提供；
- 汇川 PLC（或兼容 Modbus-TCP 设备），D2502、D2503 可写；
- 原始语音通知 TCP 服务及本机 pyttsx3 引擎；
- MinIO 或兼容对象存储，以及已创建的桶；
- 如需按原始微服务方式启动，还需要对应的 Nacos/组件平台环境。

主要环境变量：`RTSP_URL`、`PLC_IP`、`PLC_PORT`、`VOICE_SERVER_HOST`、`VOICE_SERVER_PORT`、`MINIO_ENDPOINT`、`MINIO_ACCESS_KEY`、`MINIO_SECRET_KEY`、`MINIO_BUCKET`。示例值见 `.env.example`。

公开环境的复跑重点是离线回放与单图 CPU 推理；RTSP、PLC、语音与 MinIO 的端到端联动结果来自原始实机测试记录。

## 当前范围与后续

- 当前代码是面向单路视频的原型实现，适合功能演示、算法验证与二次开发；要作为 7×24 无人值守服务运行，还需增强多轮调用间的状态复位、线程退出与摄像头回收，并做长时间稳定性测试。
- 模型指标来自原始验证集记录，公开仓库未重新训练；现场不同光照、遮挡、距离下的泛化表现仍需评测。
- 后续可补充：违规告警去重与冷却时间、多路 RTSP 并发、报警日志持久化、模型误检/漏检可视化复盘。

## 仓库结构

```text
safety-helmet-monitoring-system/
├─ Safety_check/                  # 检测组件：YOLOv8n 推理与违规判定
│  ├─ operations.py               # YOLOv8n、多线程抽帧推理、违规判定、截图上传
│  ├─ weight/
│  │  ├─ best2.pt                 # 当前推理加载的权重（6.2 MB）
│  │  └─ best.pt                  # 保留的早期权重（22.6 MB）
│  ├─ routes.py / init.py / server.py / functions.py
│  └─ requirements.txt / README.md / Dockerfile
├─ voice/                         # 语音告警组件：TCP 通知 + pyttsx3 离线播报
├─ hardware/hc_data_write/        # PLC 写寄存器模块，D2502 红灯、D2503 蜂鸣器
├─ connect_to_jiankong.py         # RTSP 单路预览与检测脚本
├─ label_change.py                # VOC XML → YOLO 标签转换
├─ test.py                        # 端到端编排：检测 → 声光 → 语音 → 留存
├─ demo/
│  ├─ demo_server.py              # 标准库 HTTP 回放演示服务
│  ├─ infer_image.py              # 可选的真实模型单图推理脚本
│  └─ site/                       # 离线回放页面与脱敏素材
├─ docs/                          # 架构图、检测截图、回放截图
├─ tests/test_demo_server.py      # 离线演示服务测试
├─ requirements.txt
├─ .env.example
└─ README.md
```

公开版本主要调整了连接配置与环境变量、模型路径可移植性、语音与 PLC 模块导入时的自检保护，以及 `test.py` 的路径编排；检测算法与模型权重保持原样。

## 数据与第三方组件

- 仓库不包含原始数据集、现场图片/XML、训练数据包、个人报告或 Nacos 配置；公开的检测截图背景已脱敏。
- YOLOv8/Ultralytics 的代码与权重以 AGPL-3.0 为主，使用或分发前请核对当前官方许可条款；PyTorch、OpenCV、MinIO、pyttsx3 等保留各自许可。
- 本项目用于学习交流与求职作品展示。

---

作者：周诗漫 · 2026
