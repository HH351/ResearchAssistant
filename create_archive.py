#!/usr/bin/env python3
"""
创建代码压缩包脚本
用于将 backend 目录打包，供 Dockerfile 下载使用
"""

import os
import tarfile
from pathlib import Path

# 黑名单配置
BLACKLIST = {
    'Dockerfile',
    'generate_dockerfile_content.py',
    'create_archive.py',
    'requirements.txt',
    'dockerfile_generated_content.txt',
    '__pycache__',
    '.git',
    '.venv',
    'venv',
    'env',
    '.pytest_cache',
    'test_special_chars.py',
}

BLACKLIST_EXTENSIONS = {
    '.pyc', '.pyo', '.pyd',
    '.log', '.tmp', '.cache',
}

def should_skip(path, base_path):
    """判断是否应该跳过该路径"""
    rel_path = os.path.relpath(path, base_path)
    
    # 检查路径中是否包含黑名单目录
    path_parts = Path(rel_path).parts
    for part in path_parts:
        if part in BLACKLIST:
            return True
    
    # 检查文件名
    filename = os.path.basename(path)
    if filename in BLACKLIST:
        return True
    
    # 检查扩展名
    _, ext = os.path.splitext(filename)
    if ext in BLACKLIST_EXTENSIONS:
        return True
    
    return False

def create_archive(backend_path, output_file):
    """创建 tar.gz 压缩包"""
    print(f"正在创建压缩包: {output_file}")
    
    with tarfile.open(output_file, "w:gz") as tar:
        for root, dirs, files in os.walk(backend_path):
            # 过滤目录
            dirs[:] = [d for d in dirs if not should_skip(os.path.join(root, d), backend_path)]
            
            for file in files:
                file_path = os.path.join(root, file)
                
                if should_skip(file_path, backend_path):
                    continue
                
                # 计算相对路径
                arcname = os.path.relpath(file_path, backend_path)
                
                print(f"添加文件: {arcname}")
                tar.add(file_path, arcname=arcname)
    
    # 显示文件大小
    size = os.path.getsize(output_file)
    size_mb = size / (1024 * 1024)
    print(f"\n压缩包创建完成!")
    print(f"文件路径: {output_file}")
    print(f"文件大小: {size_mb:.2f} MB ({size} bytes)")

def main():
    backend_path = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(backend_path, 'backend_files.tar.gz')
    
    print("Backend 代码压缩工具")
    print("=" * 50)
    
    create_archive(backend_path, output_file)
    
    print("\n使用说明:")
    print("1. 将 backend_files.tar.gz 上传到可访问的位置")
    print("   - GitHub Release")
    print("   - 对象存储（OSS/S3）")
    print("   - 文件服务器")
    print("2. 在 Dockerfile 中使用 wget/curl 下载并解压")
    print("   示例: RUN wget <URL> -O backend.tar.gz && tar -xzf backend.tar.gz && rm backend.tar.gz")

if __name__ == "__main__":
    main()
