#!/usr/bin/env python
# -*- coding: utf-8 -*-

from pymodbus.client import ModbusTcpClient
import os
import re

def hc_data_write(data):
    """
    写入汇川 PLC 保持寄存器（通用接口）。
    
    参数 data 字典：
        address: str  寄存器地址，支持 "D20" 或 "20" 格式
        value:   int  要写入的值（0-65535）
        ip:      str  可选，PLC IP，默认 "192.0.2.10"
        port:    int  可选，端口，默认 502
    
    返回：
        msg: "success" 或错误信息
        data: {"written": bool, "register": int, "value": int}
    """
    try:
        addr_str = data.get("address", "")
        if not addr_str:
            return {"msg": "fail: address 不能为空", "data": {"written": False}}
        
        value = int(data.get("value", 0))
        PLC_IP = data.get("ip", os.getenv("PLC_IP", "127.0.0.1"))
        PLC_PORT = int(data.get("port", 502))
        
        # 提取寄存器地址数字（支持 "D20" 或 "20"）
        match = re.search(r"\d+", addr_str)
        if not match:
            return {"msg": f"fail: 地址格式错误 '{addr_str}'", "data": {"written": False}}
        register = int(match.group())
        
        # 建立连接
        client = ModbusTcpClient(PLC_IP, port=PLC_PORT, timeout=3)

        if not client.connect():
            return {"msg": f"fail: 无法连接到 PLC {PLC_IP}:{PLC_PORT}", "data": {"written": False}}
        
        # 写单个寄存器 
        response = client.write_register(address=register, value=value)
        client.close()
        
        # 检查读取是否成功
        if response.isError():
            return {"msg": f"fail: 写入失败 {response}", "data": {"written": False}}
        
        return {
            "msg": "success",
            "data": {"written": True, "register": register, "value": value}
        }
    
    except Exception as e:
        return {"msg": f"fail: {str(e)}", "data": {"written": False}}
    
    finally:
        # 无论成功或失败，关闭连接
        client.close()

if __name__ == "__main__":
    # Local hardware smoke calls kept from the original module.
    result_red = hc_data_write({"address": "D2502", "value": 1})
    print("红灯控制:", result_red)
    result_buzzer = hc_data_write({"address": "D2503", "value": 1})
    print("蜂鸣器控制:", result_buzzer)
