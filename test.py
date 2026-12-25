#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
整体端到端测试脚本（模拟组件编排平台调用）
测试链路：RTSP采集 → 目标检测 → 违规判定 →MinIO上传 → PLC报警 → 语音播报
"""
import sys
import os
import time
import json

# 添加组件路径，以便能导入各个组件的 operations
import sys
import os
import importlib.util

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def import_from_path(module_name, file_path):
    """
    从指定路径动态导入模块
    """
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# 导入安全帽检测组件
Safety_ops = import_from_path(
    'safety_ops',
    os.path.join(BASE_DIR, '3223005202_Safety_check', 'operations.py')
)
Safety = Safety_ops.Safety   # 取出 Safety 函数

# 导入语音组件
Voice_ops = import_from_path(
    'voice_ops',
    os.path.join(BASE_DIR, '3223005202_voice', 'operations.py')
)
voice = Voice_ops.voice      # 取出 voice 函数

# 导入PLC写入函数
PLC_ops = import_from_path(
    'plc_ops',
    os.path.join(BASE_DIR, 'hardware', '3223005202_hc_data_write', 'operations.py')
)
hc_data_write = PLC_ops.hc_data_write      # 取出 hc_data_write 函数
  
# ===================== 全局配置 =====================
RTSP_URL = os.getenv("RTSP_URL", "rtsp://user:password@192.0.2.240:554/cam/realmonitor?channel=1&subtype=0")

# PLC 配置
PLC_IP = os.getenv("PLC_IP", "192.0.2.231")
PLC_PORT = 502
PLC_ADDR_RED = 2502      # 红灯
PLC_ADDR_BUZZER = 2503   # 蜂鸣器

# ===================== 测试主流程 =====================
def test_full_pipeline():
    # ---------- 步骤1：调用安全帽检测组件 ----------
    print("\n📹 [步骤1] 调用安全帽检测组件 ")
    result = Safety({"url": RTSP_URL})

    if result.get("msg") != "success":
        print(f"   ❌ 组件执行失败: {result}")
        return False

    print(f"   ✅ 组件执行成功,结果: {result.get('data', {}).get('result')}")

    # 提取违规信息
    image_url = result.get('data', {}).get('image_url')
    violation_count = result.get('data', {}).get('violation_count', 0) 

    # 假设有违规行为
    # ---------- 步骤2：触发PLC声光报警 ----------
    red_result = {"msg": "not_triggered"}
    voice_result = {"msg": "not_triggered"}

    if violation_count > 0:
        print("\n🔴 [步骤2] 触发PLC声光报警")
        
        # 点亮红灯
        red_result = hc_data_write({"address": f"D{PLC_ADDR_RED}", "value": 1, "ip": PLC_IP})
        if red_result.get("msg") == "success":
            print(f"   ✅ 红灯已点亮 (D{PLC_ADDR_RED}=1)")
        else:
            print(f"   ❌ 红灯控制失败: {red_result}")
        
        # 启动蜂鸣器
        buzzer_result = hc_data_write({"address": f"D{PLC_ADDR_BUZZER}", "value": 1, "ip": PLC_IP})
        if buzzer_result.get("msg") == "success":
            print(f"   ✅ 蜂鸣器已启动 (D{PLC_ADDR_BUZZER}=1)")
        else:
            print(f"   ❌ 蜂鸣器控制失败: {buzzer_result}")
        
        # 保持报警状态3秒
        print("   ⏳ 报警持续3秒...")
        time.sleep(3)
        
        # 复位
        hc_data_write({"address": f"D{PLC_ADDR_RED}", "value": 0, "ip": PLC_IP})
        hc_data_write({"address": f"D{PLC_ADDR_BUZZER}", "value": 0, "ip": PLC_IP})

    # ---------- 步骤4：文字转语音播报 ----------
    if violation_count > 0:
        print("\n🔊 [步骤4] 调用文字转语音组件 (voice)")
        voice_result = voice({"inputText": "警告：检测到未佩戴安全帽，请立即佩戴"})
        if voice_result.get("msg") == "success":
            print(f"   ✅ 语音播报执行成功")
        else:
            print(f"   ❌ 语音播报失败: {voice_result}")

    # 测试结果汇总
    print("\n" + "=" * 70)
    print("📊 测试结果")
    print("=" * 70)
    print(f"   {'✅' if result.get('msg') == 'success' else '❌'} 安全帽检测组件:  {'通过' if result.get('msg') == 'success' else '失败'}")
    print(f"   {'✅' if violation_count > 0 and red_result.get('msg') == 'success' else '⏭️ '} PLC红灯报警:        {'触发成功' if violation_count > 0 and red_result.get('msg') == 'success' else '未触发（无违规）'}")
    print(f"   {'✅' if violation_count > 0 and voice_result.get('msg') == 'success' else '⏭️ '} 语音播报:           {'播报成功' if violation_count > 0 and voice_result.get('msg') == 'success' else '未触发（无违规）'}")
    print("=" * 70)
    
    return True


# ===================== 入口 =====================
if __name__ == "__main__":
    test_full_pipeline()
