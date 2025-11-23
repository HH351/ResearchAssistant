# 云服务器部署指南

本文档介绍如何将 Research Assistant 部署到云服务器或容器平台。

## 🌐 Bohrium 容器平台部署（子路径部署）

如果您要部署到 Bohrium（https://www.bohrium.com/apps/easyresearch）或其他需要在子路径下运行的容器平台：

### 前端构建配置

使用专门的部署构建命令（已设置正确的 BASE_PATH）：

```bash
pnpm build:deploy
```

这会：
1. 设置 Vite 的 `base` 为 `/apps/easyresearch`
2. 设置 API_BASE_URL 为 `/apps/easyresearch`（生产环境）
3. 将构建产物输出到 `dist/` 目录

### 后端配置

后端需要设置 `ROOT_PATH` 环境变量：

```bash
export ROOT_PATH=/apps/easyresearch
python main.py
```

或在容器的环境变量中配置：
```env
ROOT_PATH=/apps/easyresearch
```

### 关键修改说明

1. **`src/lib/api.ts`**: API_BASE_URL 在生产环境自动设置为 `/apps/easyresearch`
2. **`vite.config.ts`**: 通过 `BASE_PATH` 环境变量控制资源路径
3. **`backend/main.py`**: 通过 `root_path` 参数支持子路径部署
4. **`package.json`**: 新增 `build:deploy` 脚本用于部署构建

### 部署步骤

1. 构建前端（会自动放到 backend/static 目录）：
   ```bash
   pnpm build:deploy
   ```

2. 将整个项目打包上传到容器平台

3. 在容器平台配置环境变量：
   ```
   ROOT_PATH=/apps/easyresearch
   ```

4. 启动后端服务，后端会自动服务 static 目录下的前端文件

---

## 📋 常规云服务器部署准备

### 1. 服务器要求
- 操作系统：Linux (Ubuntu 20.04+ 推荐)
- CPU：2核+
- 内存：4GB+
- 磁盘：20GB+
- Python 3.8+
- Node.js 16+
- MySQL 8.0+
- Nginx (用于反向代理)

### 2. 域名和 SSL (可选但推荐)
- 已注册的域名
- SSL 证书 (可使用 Let's Encrypt 免费证书)

## 🚀 部署步骤

### 第一步：准备服务器环境

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装必要软件
sudo apt install -y python3-pip python3-venv mysql-server nginx git

# 安装 Node.js (使用 nvm)
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash
source ~/.bashrc
nvm install 18
nvm use 18

# 安装 pnpm
npm install -g pnpm
```

### 第二步：配置 MySQL

```bash
# 启动 MySQL 并配置
sudo systemctl start mysql
sudo systemctl enable mysql
sudo mysql_secure_installation

# 创建数据库
sudo mysql -u root -p
```

```sql
CREATE DATABASE research_assistant CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'research_user'@'localhost' IDENTIFIED BY 'your_secure_password';
GRANT ALL PRIVILEGES ON research_assistant.* TO 'research_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### 第三步：部署后端

```bash
# 克隆代码
cd /opt
sudo git clone <your-repo-url> easy_research
sudo chown -R $USER:$USER /opt/easy_research
cd /opt/easy_research/backend

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
nano .env
```

编辑 `.env` 文件，配置以下内容：

```env
# 服务器配置（绑定到所有接口）
API_HOST=0.0.0.0
API_PORT=8006

# 数据库配置
DATABASE_URL=mysql+pymysql://research_user:your_secure_password@localhost:3306/research_assistant

# JWT 配置（生产环境使用强随机密钥）
SECRET_KEY=your-very-long-and-random-secret-key-change-this-in-production

# 其他 API 配置...
```

```bash
# 初始化数据库
mysql -u research_user -p research_assistant < research_assistant.sql

# 测试运行
python main.py
# 按 Ctrl+C 停止
```

### 第四步：配置后端系统服务

创建 systemd 服务文件：

```bash
sudo nano /etc/systemd/system/research-backend.service
```

添加以下内容：

```ini
[Unit]
Description=Research Assistant Backend
After=network.target mysql.service

[Service]
Type=simple
User=your-username
WorkingDirectory=/opt/easy_research/backend
Environment="PATH=/opt/easy_research/backend/venv/bin"
ExecStart=/opt/easy_research/backend/venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
# 重新加载 systemd 配置
sudo systemctl daemon-reload

# 启动服务
sudo systemctl start research-backend

# 设置开机自启
sudo systemctl enable research-backend

# 查看服务状态
sudo systemctl status research-backend

# 查看日志
sudo journalctl -u research-backend -f
```

### 第五步：部署前端

```bash
cd /opt/easy_research

# 创建生产环境配置
nano .env.production
```

添加以下内容（根据你的实际情况修改）：

```env
# 使用服务器 IP 或域名
VITE_API_BASE_URL=http://your-server-ip:8006

# 或者使用域名（推荐）
# VITE_API_BASE_URL=https://api.yourdomain.com
```

```bash
# 安装依赖
pnpm install

# 构建生产版本
pnpm build

# 构建产物在 dist/ 目录
ls -la dist/
```

### 第六步：配置 Nginx

创建 Nginx 配置文件：

```bash
sudo nano /etc/nginx/sites-available/research-assistant
```

**方案 A：使用 IP 访问（简单）**

```nginx
server {
    listen 80;
    server_name your-server-ip;

    # 前端静态文件
    location / {
        root /opt/easy_research/dist;
        try_files $uri $uri/ /index.html;
    }

    # 后端 API 代理
    location /api {
        proxy_pass http://localhost:8006;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_cache_bypass $http_upgrade;
    }

    # 后端其他路由
    location ~ ^/(auth|workspaces|papers|mindmap|chat|sessions|ideas) {
        proxy_pass http://localhost:8006;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_cache_bypass $http_upgrade;
    }
}
```

**方案 B：使用域名 + HTTPS（推荐）**

```nginx
# HTTP 重定向到 HTTPS
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    return 301 https://$server_name$request_uri;
}

# HTTPS 配置
server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;

    # SSL 证书配置（使用 Let's Encrypt）
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # 前端静态文件
    location / {
        root /opt/easy_research/dist;
        try_files $uri $uri/ /index.html;
    }

    # 后端 API 代理
    location /api {
        proxy_pass http://localhost:8006;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # 后端其他路由
    location ~ ^/(auth|workspaces|papers|mindmap|chat|sessions|ideas) {
        proxy_pass http://localhost:8006;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }
}
```

启用配置：

```bash
# 创建软链接
sudo ln -s /etc/nginx/sites-available/research-assistant /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启 Nginx
sudo systemctl restart nginx
sudo systemctl enable nginx
```

### 第七步：配置防火墙

```bash
# 允许 HTTP 和 HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 如果直接访问后端（不推荐）
sudo ufw allow 8006/tcp

# 允许 SSH (如果未开启)
sudo ufw allow 22/tcp

# 启用防火墙
sudo ufw enable

# 查看状态
sudo ufw status
```

### 第八步：配置 SSL 证书 (使用 Let's Encrypt)

```bash
# 安装 Certbot
sudo apt install certbot python3-certbot-nginx -y

# 获取证书
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# 测试自动续期
sudo certbot renew --dry-run

# Certbot 会自动配置 Nginx 和设置自动续期
```

### 第九步：更新后端 CORS 配置

编辑后端的 `.env` 文件，添加你的前端域名：

```env
# 如果使用域名
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com

# 如果使用 IP（开发环境）
CORS_ORIGINS=http://your-server-ip
```

重启后端服务：

```bash
sudo systemctl restart research-backend
```

## ✅ 验证部署

### 1. 检查后端服务

```bash
# 查看后端日志
sudo journalctl -u research-backend -f

# 测试后端 API
curl http://localhost:8006/health

# 如果使用域名
curl https://yourdomain.com/health
```

### 2. 检查 Nginx

```bash
# 查看 Nginx 状态
sudo systemctl status nginx

# 查看 Nginx 错误日志
sudo tail -f /var/log/nginx/error.log
```

### 3. 测试前端访问

在浏览器中访问：
- 使用 IP: `http://your-server-ip`
- 使用域名: `https://yourdomain.com`

打开开发者工具 (F12) 检查：
1. Network 标签 - 确认 API 请求正常
2. Console 标签 - 检查是否有错误
3. Application > Cookies - 确认 cookie 正常设置

## 🔧 维护和更新

### 更新代码

```bash
cd /opt/easy_research

# 拉取最新代码
git pull

# 更新后端
cd backend
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart research-backend

# 更新前端
cd ..
pnpm install
pnpm build
sudo systemctl reload nginx
```

### 查看日志

```bash
# 后端日志
sudo journalctl -u research-backend -f

# Nginx 访问日志
sudo tail -f /var/log/nginx/access.log

# Nginx 错误日志
sudo tail -f /var/log/nginx/error.log

# 系统日志
sudo tail -f /var/log/syslog
```

### 数据库备份

```bash
# 创建备份脚本
nano /opt/easy_research/backup.sh
```

```bash
#!/bin/bash
BACKUP_DIR="/opt/backups/research_assistant"
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p $BACKUP_DIR

# 备份数据库
mysqldump -u research_user -p'your_password' research_assistant > $BACKUP_DIR/db_$DATE.sql

# 压缩
gzip $BACKUP_DIR/db_$DATE.sql

# 删除 30 天前的备份
find $BACKUP_DIR -name "db_*.sql.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_DIR/db_$DATE.sql.gz"
```

```bash
# 设置权限
chmod +x /opt/easy_research/backup.sh

# 添加定时任务（每天凌晨 2 点备份）
crontab -e
```

添加：
```
0 2 * * * /opt/easy_research/backup.sh >> /var/log/research_backup.log 2>&1
```

## 🐛 常见问题排查

### 1. 502 Bad Gateway

检查：
- 后端服务是否运行：`sudo systemctl status research-backend`
- 端口是否正确：`netstat -tlnp | grep 8006`
- 防火墙配置

### 2. CORS 错误

检查：
- 后端 `.env` 中 `CORS_ORIGINS` 配置
- 前端 `.env.production` 中 `VITE_API_BASE_URL` 配置
- Nginx 代理配置

### 3. Cookie 未设置

检查：
- 前端和后端是否在同一域名/子域名下
- 如果跨域，需要特殊的 CORS 和 Cookie 配置
- HTTPS 环境下 Cookie 的 `Secure` 和 `SameSite` 属性

### 4. 静态文件 404

检查：
- 前端构建是否成功：`ls -la dist/`
- Nginx root 路径是否正确
- 文件权限：`sudo chmod -R 755 /opt/easy_research/dist`

## 🔒 安全加固

1. **定期更新系统**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

2. **配置防火墙规则**
   - 只开放必要端口
   - 考虑使用 fail2ban 防止暴力攻击

3. **数据库安全**
   - 使用强密码
   - 限制远程访问
   - 定期备份

4. **使用 HTTPS**
   - 强制 HTTPS 访问
   - 配置 HSTS 头部

5. **监控和日志**
   - 配置日志轮转
   - 监控异常访问
   - 使用监控工具（如 Prometheus + Grafana）

## 📞 获取帮助

如遇到问题：
1. 查看日志文件
2. 检查服务状态
3. 验证配置文件
4. 查阅 README.md 中的常见问题
5. 提交 Issue

---

祝部署顺利！🎉
