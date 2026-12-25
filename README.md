# 安全帽智能监测与告警系统

**Safety Helmet Monitoring & Alert System** · YOLOv8n 目标检测 × RTSP 实时推理 × PLC 联动告警

以 RTSP 视频流为输入，用 YOLOv8n 识别未佩戴安全帽目标；发现违规后，通过 Modbus-TCP 写入汇川 PLC 寄存器联动红灯、蜂鸣器，pyttsx3 离线语音播报，并将带检测框的违规截图上传 MinIO 留证。

> 这是**原始项目的公开脱敏整理版**。原始项目记录显示已在实验硬件上跑通端到端链路；公开环境不重新连接现场摄像头、PLC、语音服务器和 MinIO。仓库内置的离线演示是历史记录回放，不冒充实机运行。

![安全帽智能监测与告警系统架构流程图](docs/architecture.png)

## 快速运行：零依赖离线回放

需要 Python 3.10+，不需要安装第三方包，也不需要 RTSP 摄像头、PLC 或 MinIO。

```powershell
python demo\demo_server.py
```

打开 <http://127.0.0.1:18090>。页面会自动回放一次完整告警链路，也可以点击“重新播放告警链路”。按 `Ctrl+C` 停止。

![离线回放演示截图](docs/demo-desktop.png)

离线演示展示什么：

- 原始前端检测截图中的 `no_hat 0.85` 标注（背景已脱敏）；
- 根据项目原始实机测试记录回放的四个阶段：违规检测 → 声光报警 → 语音提醒 → 证据留存；
- 页面明确标注“离线回放演示 · 不连接现场硬件”，不伪称当前正在读摄像头或写 PLC。

## 原始实机效果与模型记录

原始检测截图：模型输出 `no_hat 0.85`，对应未佩戴安全帽，背景已模糊脱敏。

![原始检测截图，背景已脱敏](docs/detection_person.png)

### 模型验证集记录

数据来自原始项目报告，验证集 **607 张图像、9925 个标签**。这不是现场长期实测，也不等同于所有光线、距离、遮挡条件下的表现。

| 类别 | 精确率 P | 召回率 R | mAP@0.5 | mAP@0.5:0.95 |
|---|---:|---:|---:|---:|
| 全部 | 93.6% | 86.7% | 93.3% | 59.9% |

训练设置：YOLOv8n，30 epochs，输入 640×640，batch=16。原始记录称训练环境为 Kaggle Tesla T4。

### 原始实机测试记录

在摄像头视野内安排 1 名未佩戴安全帽人员，原始端到端联动测试记录：

1. 检出违规 1 人未佩戴安全帽；
2. 红灯点亮、蜂鸣器启动，报警完成后复位；
3. 离线语音播报执行成功；
4. 带框违规截图已上传 MinIO。

该记录来自原始项目报告/源码；本次公开整理没有重新接入真实设备复跑，因此不把离线回放当作新一轮实机实测。

## 仓库内容

```text
safety-helmet-monitoring-system/
├─ 3223005202_Safety_check/       # 原始检测组件（脱敏与可移植性修复）
│  ├─ operations.py               # YOLOv8n、多线程抽帧推理、违规判定、截图上传
│  ├─ weight/
│  │  ├─ best2.pt                 # operations.py 实际加载的模型（6.2 MB）
│  │  └─ best.pt                  # 原目录保留的早期模型（22.6 MB，未被当前组件引用）
│  ├─ routes.py / init.py / server.py / functions.py
│  ├─ requirements.txt / README.md / Dockerfile
├─ 3223005202_voice/              # 原始语音告警组件，TCP 通知 + pyttsx3 离线播报
├─ hardware/3223005202_hc_data_write/ # 原联动测试依赖的 PLC 写寄存器模块（脱敏）
├─ connect_to_jiankong.py        # 原始 RTSP 单路预览与检测脚本
├─ label_change.py               # 原始 VOC XML → YOLO 标签转换脚本
├─ test.py                       # 原始端到端编排测试（脱敏并适配当前写入接口）
├─ demo/
│  ├─ demo_server.py              # 新增：标准库 HTTP 回放演示服务器
│  ├─ infer_image.py              # 新增：可选的本地真实模型推理脚本
│  └─ site/                       # 新增：回放演示页面与脱敏截图素材
├─ docs/                          # 架构图、原始脱敏截图、离线演示截图
├─ tests/test_demo_server.py      # 新增：离线演示服务无依赖测试
├─ requirements.txt               # 新增：原始推理/告警运行环境依赖建议
├─ .env.example                   # 新增：环境变量示例，不含真实凭据
└─ README.md
```

`best.pt` 是原目录中的较早模型，训练元数据为 300 epochs、imgsz=960；当前 `operations.py` 引用的是 `best2.pt`（30 epochs、imgsz=640、batch=16）。两者均保留，实际推理路径以 `best2.pt` 为准。

原始基础权重 `yolov8n.pt`、828 MB 的标注数据集、1075 MB 原始图片/XML 及 Nacos 配置未上传。训练验证指标来自原始记录，公开仓库不包含完整数据集。

## 原始代码流程

1. **RTSP 视频接入**：`Safety(data)` 接收 `{"url": "rtsp://..."}`，`cv2.VideoCapture` 持续读帧。
2. **抽帧与并行推理**：主线程按采样间隔取帧放入队列；3 个工作线程消费队列，每帧调用 YOLOv8n。
3. **违规判定**：`CLASS_WITH_HAT = 0`、`CLASS_NO_HAT = 1`；`no_hat` 目标数对应未佩戴人数。
4. **画框与证据**：存在违规时 `results.plot()` 绘制检测框，上传 MinIO 并返回截图 URL。
5. **声光与语音**：`test.py` 编排 PLC 写寄存器与语音组件；红灯 D2502、蜂鸣器 D2503；语音文本为“警告：检测到未佩戴安全帽，请立即佩戴”。

### 模型类别命名说明

实际 `best2.pt` 的类别名是 `{0: "with_hat", 1: "no_hat"}`，与原 `operations.py` 的常量一致。原始项目报告/说明图为了叙述方便使用了 `hat / person` 的说法；本仓库按权重与代码的真实名称记录，不修改权重类别。

## 为公开或可运行做的修改

只改运行所需的连接配置与兼容问题，不重写检测算法：

- **凭据脱敏**：`Safety_check/operations.py` 中 MinIO 地址/账号/密钥改为环境变量；`connect_to_jiankong.py` 与 `test.py` 的 RTSP 账号替换为文档占位地址；语音服务器地址改为环境变量。
- **模型路径可移植**：`Safety_check/operations.py` 仍加载 `weight/best2.pt`，默认路径改为相对代码文件定位，避免必须从特定工作目录启动。
- **语音组件导入安全**：`3223005202_voice/operations.py` 末尾原本在 import 时就执行自检播报，现由 `if __name__ == "__main__":` 保护；语音逻辑不变。
- **PLC 写入依赖**：`hardware/3223005202_hc_data_write/operations.py` 来自相关采集项目的原始模块，只做登录配置脱敏，并给原文件底部自动执行的自检调用加上 `__main__` 保护。
- **测试脚本兼容**：`test.py` 原本硬编码了别的本地绝对路径，且以旧式两参数调用 `hc_data_write`；现改用仓库内相对路径和实际的一参字典接口，同时初始化无违规时的结果变量。硬件路径仍需真实设备才能运行。
- **未改动**：`label_change.py` 与两个组件的 `routes.py`、`init.py`、`server.py`、`functions.py` 等业务框架保持原样；`label_change.py` 可直接读原始 VOC XML 并与 YOLO 标签格式对应。

> 原始服务 `requirements.txt` 只列出组件平台依赖，未列出 YOLO/OpenCV/MinIO 等库；根目录 `requirements.txt` 是本次另外整理的运行依赖，原始每服务依赖仍保留在原位置。

## 可选：用原始权重在本机对图片做真实推理

只跑离线回放不需要这一步。要实际加载 YOLOv8n，需要安装 PyTorch、Ultralytics 等（CPU 即可）：

```powershell
pip install -r requirements.txt
python demo\infer_image.py --source 你的图片.jpg --output 标注结果.jpg
```

脚本默认加载仓库原始 `best2.pt`，CPU 运行，输出每一类目标、置信度、框坐标及 `violation` 布尔结果。它不需要 RTSP、PLC、MinIO 或联网。

新增此脚本的验证记录：本次清理使用原始验证集的一张本地图片做 CPU 推理，模型加载成功并检出 `with_hat 0.8714`、`no_hat 0.8160`，规则判定 `violation=true`。该原始数据集图片未上传到公开仓库。

## 复现真实硬件链路需要什么

- RTSP 摄像头（真实地址与密码只应放在本地 `.env` 或环境变量，不要提交）；
- 汇川 PLC 及可写的 D2502、D2503 寄存器，Modbus-TCP 可达；
- 原始语音通知 TCP 服务及本地 pyttsx3 语音引擎；
- MinIO 或兼容对象存储，以及已创建的桶；
- 原始 Nacos/组件平台（如按原始微服务方式启动），或按 `demo/infer_image.py` 直接调用推理核心。

```text
RTSP_URL
PLC_IP / PLC_PORT
VOICE_SERVER_HOST / VOICE_SERVER_PORT
MINIO_ENDPOINT / MINIO_ACCESS_KEY / MINIO_SECRET_KEY / MINIO_BUCKET
```

原始 `test.py` 与组件服务依赖这些外部系统；**本次公开环境只实测了离线回放与单图 CPU 推理，没有伪造 PLC、语音服务器或 MinIO 已连通**。

## 测试与验证

```powershell
python -m unittest discover -s tests -v
```

- 4 项测试覆盖离线演示的 `/api/health`、页面标题与回放声明、脱敏 PNG 资源、四步告警前端脚本。
- 浏览器实测：标题/页面正常，截图资源加载成功，4 个告警步骤完成，1440px 宽度无横向溢出，控制台无报错。
- 真实模型单图推理：原始 `best2.pt` 在 CPU 上加载并输出 `with_hat` / `no_hat`；脱敏后的原始 `Safety_check/operations.py` 也已实际导入成功，类别映射为 0=`with_hat`、1=`no_hat`，线程数 3、抽帧间隔 0.3 秒。
- 脱敏后的原始语音组件可导入（自检播报已不会在 import 时触发），`bytes_to_hex(b"OK")` 返回 `4F4B`；本机语音包可初始化，空文本校验返回 error。没有向真实语音服务器或 PLC 发送数据。
- 全部公开 Python 文件通过语法解析；内网地址、真实 RTSP 密码、硬编码 MinIO 密钥已清理。文档占位 `user:password@192.0.2.240` 仅为示例，真实值需通过 `RTSP_URL` 环境变量注入。

## 数据与隐私

- 未上传数据集、原始现场图片/XML、模型训练数据包、个人报告或 Nacos 配置。
- 公开的检测截图背景已脱敏，是原始项目说明用图；离线回放页使用该图。
- 原始实机测试记录是项目已完成的证据；离线回放是供 HR/面试官低门槛查看的展示，不是再次实机测试。

## 第三方许可

- YOLOv8 / Ultralytics 遵循其各自的许可（Ultralytics YOLOv8 代码及权重以 AGPL-3.0 为主，使用前请核对当前官方条款）；PyTorch、OpenCV、MinIO、pyttsx3 等保留各自许可。
- 本项目仅用于求职作品说明与学习交流；不包含来源不明或真实敏感的数据。
