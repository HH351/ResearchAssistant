#!/usr/bin/env python3
"""
验证 Dockerfile 解决方案
帮助用户检查各方案的可行性
"""

import os
import subprocess
import sys

def check_git_repo():
    """检查是否是 Git 仓库"""
    print("\n🔍 检查 Git 仓库状态...")
    try:
        result = subprocess.run(
            ["git", "status"],
            capture_output=True,
            text=True,
            cwd=os.path.dirname(os.path.abspath(__file__))
        )
        if result.returncode == 0:
            print("  ✅ 已初始化 Git 仓库")
            
            # 检查远程仓库
            remote_result = subprocess.run(
                ["git", "remote", "-v"],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.abspath(__file__))
            )
            if remote_result.stdout.strip():
                print("  ✅ 已配置远程仓库")
                print(f"     {remote_result.stdout.strip().split()[1]}")
                return "READY"
            else:
                print("  ⚠️  未配置远程仓库")
                return "NEED_REMOTE"
        else:
            print("  ❌ 未初始化 Git 仓库")
            return "NOT_INIT"
    except FileNotFoundError:
        print("  ❌ Git 未安装")
        return "NO_GIT"

def check_archive():
    """检查压缩包"""
    print("\n🔍 检查压缩包...")
    backend_path = os.path.dirname(os.path.abspath(__file__))
    archive_path = os.path.join(backend_path, "backend_files.tar.gz")
    
    if os.path.exists(archive_path):
        size = os.path.getsize(archive_path)
        size_mb = size / (1024 * 1024)
        print(f"  ✅ 压缩包已存在: {size_mb:.2f} MB")
        return "EXISTS"
    else:
        print("  ❌ 压缩包不存在")
        return "NOT_EXISTS"

def check_dockerfile_size():
    """检查 Dockerfile 大小"""
    print("\n🔍 检查 Dockerfile 大小...")
    backend_path = os.path.dirname(os.path.abspath(__file__))
    dockerfile_path = os.path.join(backend_path, "Dockerfile")
    
    if os.path.exists(dockerfile_path):
        size = os.path.getsize(dockerfile_path)
        size_kb = size / 1024
        
        if size_kb < 10:
            print(f"  ✅ Dockerfile 大小: {size_kb:.2f} KB (非常适合)")
            return "EXCELLENT"
        elif size_kb < 50:
            print(f"  ✅ Dockerfile 大小: {size_kb:.2f} KB (合适)")
            return "GOOD"
        elif size_kb < 100:
            print(f"  ⚠️  Dockerfile 大小: {size_kb:.2f} KB (可能超限)")
            return "WARNING"
        else:
            print(f"  ❌ Dockerfile 大小: {size_kb:.2f} KB (过大)")
            return "TOO_LARGE"
    else:
        print("  ℹ️  Dockerfile 不存在")
        return "NOT_EXISTS"

def recommend_solution():
    """推荐解决方案"""
    print("\n" + "=" * 60)
    print("📊 解决方案推荐")
    print("=" * 60)
    
    git_status = check_git_repo()
    archive_status = check_archive()
    dockerfile_status = check_dockerfile_size()
    
    print("\n" + "=" * 60)
    print("💡 建议方案")
    print("=" * 60)
    
    # 推荐 Git Clone
    if git_status == "READY":
        print("\n✨ 方案 1: Git Clone（推荐）")
        print("   理由: 您已配置 Git 仓库，可以直接使用")
        print("   步骤:")
        print("   1. 确保代码已推送: git push")
        print("   2. 复制模板: cp Dockerfile.example.git Dockerfile")
        print("   3. 修改仓库 URL")
        
    elif git_status == "NEED_REMOTE":
        print("\n✨ 方案 1: Git Clone（推荐，需配置）")
        print("   理由: Git 仓库已初始化")
        print("   步骤:")
        print("   1. 添加远程仓库:")
        print("      git remote add origin <your-repo-url>")
        print("   2. 推送代码: git push -u origin main")
        print("   3. 复制模板: cp Dockerfile.example.git Dockerfile")
    
    # 推荐压缩包方案
    if archive_status == "EXISTS":
        print("\n✨ 方案 2: 压缩包下载（可用）")
        print("   理由: 压缩包已生成")
        print("   步骤:")
        print("   1. 上传 backend_files.tar.gz 到文件托管服务")
        print("   2. 获取下载 URL")
        print("   3. 复制模板: cp Dockerfile.example.wget Dockerfile")
        print("   4. 替换 <ARCHIVE_URL>")
    else:
        print("\n✨ 方案 2: 压缩包下载（需生成）")
        print("   理由: 适合不使用 Git 的场景")
        print("   步骤:")
        print("   1. 生成压缩包: python create_archive.py")
        print("   2. 上传到文件托管服务")
        print("   3. 复制模板: cp Dockerfile.example.wget Dockerfile")
    
    # Dockerfile 大小警告
    if dockerfile_status == "TOO_LARGE":
        print("\n⚠️  警告: 当前 Dockerfile 过大，建议使用上述方案")
    
    print("\n" + "=" * 60)
    print("📚 详细文档: DOCKERFILE_SOLUTIONS.md")
    print("=" * 60)

def main():
    print("=" * 60)
    print("🚀 Dockerfile 解决方案验证工具")
    print("=" * 60)
    
    recommend_solution()
    
    print("\n✅ 验证完成！")

if __name__ == "__main__":
    main()
