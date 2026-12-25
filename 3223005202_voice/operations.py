#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
import socket
import time
import json
import sys
import pyttsx3
from datetime import datetime

# ===================== 配置项 =====================
# 默认PLC连接信息
DEFAULT_PLC_IP = os.getenv("VOICE_SERVER_HOST", "127.0.0.1")
DEFAULT_PLC_PORT = int(os.getenv("VOICE_SERVER_PORT", "50000"))
# 语音配置
TTS_RATE = 150  # 语速
TTS_VOLUME = 5  # 音量


# ===================== 工具函数 =====================
def log_message(message):
    """打印带时间戳的日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp}   {message}")


def init_tts():
    """初始化语音合成引擎（指定可用语音，避免语音包加载失败）"""
    try:
        engine = pyttsx3.init()
        engine.setProperty('rate', TTS_RATE)
        engine.setProperty('volume', TTS_VOLUME)

        # 获取系统可用语音列表，选择第一个可用语音
        voices = engine.getProperty('voices')
        if voices:
            engine.setProperty('voice', voices[0].id)
            log_message(f"成功加载语音包: {voices[0].id}")
        else:
            log_message("警告：系统无可用语音包，播报功能可能异常")

        return engine
    except Exception as e:
        log_message(f"语音引擎初始化失败: {e}")
        return None


def speak_text(engine, text):
    """语音播报文本"""
    if not engine:
        return False
    try:
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception as e:
        log_message(f"语音播报失败: {e}")
        return False


def bytes_to_hex(data):
    """字节转十六进制字符串"""
    return ''.join([f'{byte:02X}' for byte in data])


# ===================== 核心功能 =====================
def send_and_speak(text, host, port):
    """
    核心功能：连接服务器 + 发送消息 + 接收回复 + 语音播报
    :param text: 要发送和播报的文本
    :param host: 服务器IP
    :param port: 服务器端口
    :return: 字典格式的结果
    """
    # 1. 初始化语音引擎
    tts_engine = init_tts()

    # 2. 校验输入文本
    if not text.strip():
        return {
            'msg': 'error',
            'data': {'isSuccess': False, 'error': '输入文本不能为空'}
        }

    # 语音引擎初始化失败，直接返回error
    if not tts_engine:
        return {
            'msg': 'error',
            'data': {'isSuccess': False, 'error': '语音引擎初始化失败，无法执行播报'}
        }

    # 3. 处理消息格式（确保以#开头）
    send_text = text if text.startswith("#") else f"#{text}"

    # 4. 创建Socket并连接
    client_socket = None
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.settimeout(3.0)  
        client_socket.connect((host, port))
        log_message(f"成功连接到 {host}:{port}")

        # 5. 发送消息
        client_socket.sendall(send_text.encode('gb2312'))
        log_message(f"发送消息: {send_text}")

        # 6. 接收回复（最多等待3秒）
        try:
            recv_data = client_socket.recv(1024)
            if recv_data:
                hex_data = bytes_to_hex(recv_data)
                if hex_data.strip() == "4F4B":
                    log_message("收到回复：OK")
                elif hex_data.strip() == "0800":
                    log_message("收到回复：OL")
                else:
                    log_message(f"收到回复：{hex_data}")
            else:
                log_message("服务器关闭了连接")
        except socket.timeout:
            log_message("接收回复超时（未收到服务器响应）")

        # 7. 语音播报
        playback_success = speak_text(tts_engine, text)

        # 8. 返回成功结果
        return {
            'msg': 'success',
            'data': {'isSuccess': playback_success}
        }

    except Exception as e:
        log_message(f"操作失败: {str(e)}")
        return {
            'msg': 'error',
            'data': {'isSuccess': False, 'error': str(e)}
        }
    finally:
        # 确保连接关闭
        if client_socket:
            try:
                client_socket.close()
                log_message("连接已关闭")
            except:
                pass


# ===================== 对外接口 =====================
def voice(data):
    """
    对外调用接口（保持原接口格式）
    :param data: 字典，必须包含inputText字段
    :return: 结构化结果
    """
    # 1. 解析命令行参数（如果有）
    args_dict = {}
    if len(sys.argv) > 1:
        try:
            args_dict = json.loads(sys.argv[1])
        except json.JSONDecodeError as e:
            log_message(f"命令行参数解析失败: {e}")

    # 2. 获取连接信息（命令行参数 > 默认值）
    host = args_dict.get('plc.ip', DEFAULT_PLC_IP)
    port = args_dict.get('plc.port', DEFAULT_PLC_PORT)

    # 3. 校验入参
    if 'inputText' not in data:
        return {
            'msg': 'error',
            'data': {'isSuccess': False, 'error': '缺少inputText字段'}
        }

    # 4. 执行核心功能
    return send_and_speak(data['inputText'],host, port)

if __name__ == "__main__":
    result = voice({"inputText": "警告：未佩戴安全帽，请立即佩戴"})
    print(result)
