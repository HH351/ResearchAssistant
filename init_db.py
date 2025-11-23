"""
数据库初始化脚本
用于创建所有数据库表结构
"""
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from sqlalchemy import inspect, text
from database import engine, Base
from models import (
    User,
    UserSettings,
    Workspace,
    Paper,
    MindmapNode,
    MindmapSummary,
    MindmapArrow,
    Session,
    Conversation,
    IdeaCard,
    SearchHistory,
    IdeaGenerationTask
)

def check_database_connection():
    """检查数据库连接"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✓ 数据库连接成功")
        return True
    except Exception as e:
        print(f"✗ 数据库连接失败: {e}")
        return False

def get_existing_tables():
    """获取已存在的表"""
    inspector = inspect(engine)
    return inspector.get_table_names()

def create_tables():
    """创建所有数据库表"""
    try:
        # 获取现有表
        existing_tables = get_existing_tables()
        
        if existing_tables:
            print(f"\n已存在的表: {', '.join(existing_tables)}")
            response = input("\n是否删除现有表并重新创建? (yes/no): ").strip().lower()
            if response == 'yes':
                print("\n正在删除现有表...")
                Base.metadata.drop_all(bind=engine)
                print("✓ 已删除所有表")
        
        # 创建所有表
        print("\n正在创建数据库表...")
        Base.metadata.create_all(bind=engine)
        
        # 验证创建的表
        created_tables = get_existing_tables()
        print(f"\n✓ 成功创建 {len(created_tables)} 个表:")
        for table in created_tables:
            print(f"  - {table}")
        
        return True
    except Exception as e:
        print(f"\n✗ 创建表失败: {e}")
        return False

def show_table_info():
    """显示表结构信息"""
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    print("\n" + "="*60)
    print("数据库表结构信息")
    print("="*60)
    
    for table_name in tables:
        print(f"\n表名: {table_name}")
        print("-" * 60)
        
        # 获取列信息
        columns = inspector.get_columns(table_name)
        print("列:")
        for col in columns:
            nullable = "NULL" if col['nullable'] else "NOT NULL"
            default = f" DEFAULT {col['default']}" if col['default'] else ""
            print(f"  - {col['name']}: {col['type']} {nullable}{default}")
        
        # 获取主键
        pk = inspector.get_pk_constraint(table_name)
        if pk['constrained_columns']:
            print(f"主键: {', '.join(pk['constrained_columns'])}")
        
        # 获取外键
        fks = inspector.get_foreign_keys(table_name)
        if fks:
            print("外键:")
            for fk in fks:
                print(f"  - {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
        
        # 获取索引
        indexes = inspector.get_indexes(table_name)
        if indexes:
            print("索引:")
            for idx in indexes:
                unique = "UNIQUE" if idx['unique'] else ""
                print(f"  - {idx['name']}: {', '.join(idx['column_names'])} {unique}")

def main():
    """主函数"""
    print("="*60)
    print("Easy Research 数据库初始化")
    print("="*60)
    
    # 检查数据库连接
    if not check_database_connection():
        print("\n请检查以下配置:")
        print("1. .env 文件是否存在")
        print("2. DATABASE_URL 配置是否正确")
        print("3. 数据库服务是否已启动")
        return
    
    # 创建表
    if not create_tables():
        return
    
    # 显示表信息
    response = input("\n是否显示详细的表结构信息? (yes/no): ").strip().lower()
    if response == 'yes':
        show_table_info()
    
    print("\n" + "="*60)
    print("数据库初始化完成!")
    print("="*60)

if __name__ == "__main__":
    main()
