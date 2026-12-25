import os
import shutil
import xml.etree.ElementTree as ET
import cv2

RAW_IMAGE_DIR = "./raw_images"      # 图片文件夹
RAW_XML_DIR = "./raw_xml"          # XML 文件夹
TRAIN_LIST = "./ImageSets/Main/train.txt"           # 训练集列表
VAL_LIST = "./ImageSets/Main/val.txt"               # 验证集列表
TEST_LIST = "./ImageSets/Main/test.txt"             # 测试集列表（没有就填 ""）
# =========================================================================

CLASS_MAPPING = {
    "hat": 0,      # 戴安全帽 -> 0
    "person": 1,   # 未戴安全帽 -> 1
}

# ---------- 以下代码无需修改 ----------
TARGET_BASE = "./dataset"
for split in ["train", "val", "test"]:
    os.makedirs(os.path.join(TARGET_BASE, "images", split), exist_ok=True)
    os.makedirs(os.path.join(TARGET_BASE, "labels", split), exist_ok=True)

def convert_xml_to_yolo(xml_path, img_width, img_height):
    lines = []
    tree = ET.parse(xml_path)
    root = tree.getroot()
    for obj in root.findall('object'):
        name = obj.find('name').text
        if name not in CLASS_MAPPING:
            print(f"⚠️ 未知标签 '{name}'，跳过")
            continue
        class_id = CLASS_MAPPING[name]
        bndbox = obj.find('bndbox')
        xmin = float(bndbox.find('xmin').text)
        ymin = float(bndbox.find('ymin').text)
        xmax = float(bndbox.find('xmax').text)
        ymax = float(bndbox.find('ymax').text)
        x_center = (xmin + xmax) / 2.0 / img_width
        y_center = (ymin + ymax) / 2.0 / img_height
        width = (xmax - xmin) / img_width
        height = (ymax - ymin) / img_height
        # 裁剪防止溢出
        x_center = max(0, min(1, x_center))
        y_center = max(0, min(1, y_center))
        width = max(0, min(1, width))
        height = max(0, min(1, height))
        lines.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")
    return lines

def process_split(list_file, split_name):
    if not list_file or not os.path.exists(list_file):
        print(f"⚠️ 跳过 {split_name}（文件不存在）")
        return
    with open(list_file, 'r') as f:
        names = [line.strip() for line in f if line.strip()]
    print(f"📂 处理 {split_name}，共 {len(names)} 张图片")
    for base_name in names:
        base_no_ext = os.path.splitext(base_name)[0]
        # 查找图片
        img_path = None
        for ext in ['.jpg', '.jpeg', '.png']:
            candidate = os.path.join(RAW_IMAGE_DIR, base_no_ext + ext)
            if os.path.exists(candidate):
                img_path = candidate
                break
        if img_path is None:
            print(f"⚠️ 找不到图片: {base_no_ext}")
            continue
        # 复制图片
        dst_img = os.path.join(TARGET_BASE, "images", split_name, os.path.basename(img_path))
        shutil.copy2(img_path, dst_img)
        # 查找 XML
        xml_path = os.path.join(RAW_XML_DIR, base_no_ext + ".xml")
        if not os.path.exists(xml_path):
            print(f"⚠️ 找不到 XML: {xml_path}")
            continue
        # 读取图片尺寸
        img = cv2.imread(img_path)
        if img is None:
            print(f"⚠️ 无法读取图片: {img_path}")
            continue
        h, w = img.shape[:2]
        # 转换并写入
        yolo_lines = convert_xml_to_yolo(xml_path, w, h)
        if yolo_lines:
            dst_label = os.path.join(TARGET_BASE, "labels", split_name, base_no_ext + ".txt")
            with open(dst_label, 'w') as f:
                f.write("\n".join(yolo_lines))

process_split(TRAIN_LIST, "train")
process_split(VAL_LIST, "val")
process_split(TEST_LIST, "test")
print("🎉 整理完成！请检查 dataset/ 目录")