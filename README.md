# 运行指南

## 环境要求

- Python 3.10+
- Node.js 18+ (pnpm)
- MySQL 8.0+

## 快速启动

### 1. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 配置数据库和API密钥
```

### 2. 编译前端（可选）

```bash
./build_frontend.sh
```

将 `frontend/` 编译到 `static/` 目录。

### 3. 启动服务

```bash
sudo ./starter.sh
```

启动顺序：
1. MySQL 服务
2. 搜索代理 (127.0.0.1:8066)
3. 创意生成代理 (127.0.0.1:8089)
4. 论文阅读代理 (127.0.0.1:8008)
5. 主服务 (0.0.0.0:50001)

## 访问地址

- 主应用: http://localhost:50001
- API文档: http://localhost:50001/docs

## 日志

主服务日志输出到 `./app.log`
