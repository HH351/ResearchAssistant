#!/usr/bin/env python3
"""测试上传API是否可用"""

import requests
import sys

def test_api():
    """测试API health endpoint"""
    try:
        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code == 200:
            print("✅ 后端API已启动")
            return True
        else:
            print(f"❌ API返回错误: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ 后端API未启动或无法连接")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    success = test_api()
    sys.exit(0 if success else 1)
