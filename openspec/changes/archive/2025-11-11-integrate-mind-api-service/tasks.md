# 集成 Mind API 服务 - 任务列表

## Phase 1: 后端 - 配置与基础设施

### 1.1 配置管理
- [ ] **T1**: 更新 `backend/config.py` 添加 Mind API 配置项
  - 添加 `MIND_API_HOST` (默认: `localhost`)
  - 添加 `MIND_API_PORT` (默认: `8000`)
  - 添加 `MIND_API_TIMEOUT` (默认: `30.0` 秒)
  - 添加 `MIND_API_MAX_RETRIES` (默认: `3`)
  - 添加 `MIND_API_MAX_CONCURRENT` (默认: `5`)
- [ ] **T2**: 更新 `.env.example` 添加 Mind API 环境变量
- [ ] **T3**: 创建配置验证脚本，确保 Mind API 服务可达

### 1.2 数据库模型扩展
- [ ] **T4**: 创建数据库迁移脚本
  - 新建 `mindmap_tasks` 表
  - 扩展 `mindmap_nodes` 表（新增 JSON 字段 `source_data`）
  - 扩展 `mindmap_nodes` 表（新增字段：`source_id`, `source_text`, `bbox`, `pages`）
- [ ] **T5**: 更新 `backend/models.py` 添加新模型和字段
- [ ] **T6**: 运行数据库迁移并验证

### 1.3 服务客户端适配
- [ ] **T7**: 验证 `ai_service_client.py` 兼容 Mind API
  - 检查 Base URL 拼接逻辑
  - 验证无需认证时的行为（空 API key）
- [ ] **T8**: 添加 Mind API 特定的错误处理
  - 处理 413 Payload Too Large
  - 处理 422 Unprocessable Entity
  - 处理 PDF 解析错误

## Phase 2: 后端 - API 逻辑重构

### 2.1 Mindmap Service 重构
- [ ] **T9**: 淘汰 `backend/services/llm_service.py` 中的模拟实现
  - 删除硬编码的思维导图数据
  - 保留 `generate_research_ideas`（不受影响）
- [ ] **T10**: 重构 `LLMService` 调用 Mind API
  - 实现 `POST /api/v1/mindmap/upload` 调用
  - 实现 `POST /api/v1/mindmap/url` 调用（备用）
- [ ] **T11**: 实现任务轮询逻辑
  - 创建 `MindmapTaskService` 类
  - 实现 `poll_task_status(task_id)` 方法
- [ ] **T12**: 实现请求队列和并发控制
  - 使用信号量限制并发请求（最大 5 个）
  - 实现请求排队逻辑

### 2.2 Router 更新
- [ ] **T13**: 修改 `backend/routers/mindmap_router.py`
  - 更新 `/mindmap/parse` 端点
  - 新增 `/mindmap/tasks/{task_id}` 端点
  - 新增 `/mindmap/tasks/{task_id}/retry` 端点（重试失败任务）
- [ ] **T14**: 更新 `/mindmap/parse` 业务逻辑
  - 上传 PDF 到 Mind API（使用 Paper 记录中的 `pdf_storage_url`）
  - 创建 `MindmapTask` 记录（状态: pending）
  - 返回 task_id 给前端
- [ ] **T15**: 更新任务状态查询接口
  - 轮询 Mind API 获取最新状态
  - 状态变更时更新数据库
  - 完成时存储完整数据到 `MindmapNode`

### 2.3 错误处理与清理
- [ ] **T16**: 实现失败任务处理
  - 解析失败时更新任务状态为 failed
  - 删除失败的 Paper 记录（保持数据一致性）
  - 清理上传的 PDF 文件
- [ ] **T17**: 实现定期清理任务
  - 删除超过 24 小时的失败任务记录
  - 清理孤立文件（无对应 Paper 记录）

## Phase 3: 后端 - 数据存储映射

### 3.1 Mindmap JSON 数据映射
- [ ] **T18**: 实现 `mindmap_json` 递归存储
  - 递归遍历节点树
  - 提取所有字段：`label`, `sourceId`, `sourceText`, `sourceMarkers`, `bbox`, `pages`, `level`, `children`
  - 存储到 `MindmapNode` 表的扩展字段中
- [ ] **T19**: 实现 source_map 处理
  - 遍历 `source_map` 对象
  - 关联到对应节点（通过 `sourceId`）
  - 存储到 `MindmapNode.source_data` JSON 字段
- [ ] **T20**: 存储验证报告和 PDF 元数据
  - 在 `MindmapTask` 表中存储 `validation_report`
  - 在 `MindmapTask` 表中存储 `pdf_metadata`
- [ ] **T21**: 实现数据查询接口
  - 查询完整的思维导图树（包含所有扩展字段）
  - 查询指定节点的源文本映射

## Phase 4: 前端 - 任务状态管理

### 4.1 API 客户端更新
- [ ] **T22**: 更新 `src/lib/api.ts`
  - 新增 `getMindmapTaskStatus(task_id: string)` 接口
  - 更新 `parsePDFToMindmap()` 接口（现在返回 task_id）
  - 新增 `retryMindmapTask(task_id: string)` 接口

### 4.2 任务轮询 UI
- [ ] **T23**: 创建 `useMindmapTask` Hook
  - 实现任务状态轮询（3-5 秒间隔）
  - 管理加载状态（pending/processing/completed/failed）
  - 处理失败重试逻辑
- [ ] **T24**: 更新 `PaperReadingPage.tsx`
  - 调用 `/mindmap/parse` 获取 task_id
  - 显示任务状态指示器（Spinner + 进度文本）
  - 处理任务完成后的思维导图渲染
  - 显示失败消息和重试按钮
- [ ] **T25**: 添加用户引导
  - 解析预计时间提示（1-5 分钟）
  - 显示进度提示（"正在处理第 X 页..."）

### Phase 5: 前端 - PDF.js 预览与双向定位

**决策**：采用 **方案 B - 集成 PDF.js 显示完整 PDF 并支持高亮**

### 5.1 PDF.js 基础集成
- [ ] **T26**: 安装 PDF.js 依赖
  - `pdfjs-dist` - PDF.js 核心库
  - `@types/pdfjs-dist` - TypeScript 类型定义
  - 配置 Vite 处理 PDF.js worker（设置 `globalObject: 'this'`）
- [ ] **T27**: 创建 `PdfJsViewer` 核心组件
  - 使用 `pdfjs-dist` 加载和渲染 PDF（`PDFJS.getDocument()`）
  - 使用 `react-pdf` 或原生 canvas 渲染页面
  - 支持分页导航（上一页/下一页按钮）
  - 支持页码输入跳转（页码输入框）
  - 支持缩放控制（50%, 75%, 100%, 125%, 150%, 自适应宽度/高度）
  - 显示加载状态（progress 事件）
  - 错误处理（无效 PDF、加载失败等）

### 5.2 源文本高亮功能
- [ ] **T28**: 实现 bbox 高亮渲染
  - 理解 bbox 数据结构：页码 → 坐标数组
  - 使用 canvas 在 PDF 页面上绘制半透明矩形
  - 支持一个页面多个高亮区域
  - 高亮颜色可配置（默认黄色，rgba(255, 255, 0, 0.3)）
  - 高亮边框（可选，rgba(255, 200, 0, 0.8)）
- [ ] **T29**: 实现 PDF 自动滚动和聚焦
  - 点击思维导图节点
  - 从节点数据中提取 `pages` 和 `bbox`
  - 调用 `PdfJsViewer.goToPage(pageNumber)`
  - 滚动使高亮区域居中显示
  - 高亮区域 3 秒后淡出（使用 CSS transition）
- [ ] **T30**: 创建 `HighlightLayer` 组件
  - 独立于 PDF 渲染层的高亮覆盖层
  - 使用 canvas 或绝对定位的 div 实现
  - 支持动态添加/移除高亮（响应节点点击）
  - 高亮方法：`drawHighlight(pageNum, bboxArray, options)`
  - 清除方法：`clearHighlights()`

### 5.3 API 集成与数据流
- [ ] **T31**: 查询节点源数据接口
  - 创建 API 方法：`getNodeSourceData(nodeId: string)`
  - 调用后端 `GET /mindmap/nodes/{node_id}/source`
  - 解析响应，提取 `pages` 和 `bbox`
  - 如果 backend 未返回，直接从 mindmap_json 提取
- [ ] **T32**: 实现节点点击事件处理
  - 在思维导图组件中添加 onNodeClick 回调
  - 点击节点 → 获取 node_id
  - 调用 `api.getNodeSourceData(node_id)`
  - 获取 pages 和 bbox
  - 调用 PdfJsViewer.goToPage(pages[0])
  - 调用 HighlightLayer.drawHighlight(page, bbox)

### 5.4 分屏布局与 UI 优化
- [ ] **T33**: 设计响应式分屏布局
  - 桌面端：左侧思维导图画布（60% 宽度），右侧 PDF 预览（40% 宽度）
  - 使用 CSS Grid 或 Flexbox 实现
  - 可拖拽调整分割线位置（使用 react-split-pane 或自定义）
  - 记忆用户分割比例偏好（localStorage）
  - 双屏/单屏切换按钮（移动端默认单屏）
- [ ] **T34**: 添加视觉反馈和动画
  - 节点点击时的脉冲动画（CSS keyframes）
  - PDF 页面切换的平滑过渡（transition）
  - 高亮区域的淡入淡出（opacity transition）
  - 加载状态的 skeleton UI（Shimmer 效果）
- [ ] **T35**: 实现工具栏和快捷操作
  - Zoom 控制按钮（+ / - / 自适应宽度）
  - 页面导航（上一页/下一页/页码输入）
  - 高亮开关（显示/隐藏所有高亮区域）
  - 快捷键支持：
    - 方向键：翻页
    - Ctrl + 滚轮：缩放
    - Ctrl + 0：恢复 100%
    - H 键：切换高亮显示

### 5.5 性能优化
- [ ] **T36**: PDF.js 性能优化
  - 按需加载页面（仅渲染 viewport 内的页面）
  - 缓存已渲染的页面（使用 Map 缓存 canvas）
  - 优化高亮层的重绘（debounce）
  - 内存泄漏检测和清理（useEffect cleanup）
- [ ] **T37**: 添加加载优化
  - PDF 加载进度显示（PDFJS.getDocument 的 onProgress）
  - 高亮区域预加载（提前绘制到离屏 canvas）
  - 首次加载默认跳转到第一页
  - PDF 和思维导图并行加载

### 5.6 反向定位（可选高级功能）
- [ ] **T38**: 实现 PDF 文本选择监听
  - 监听 PDF.js 的文本选择事件
  - 获取选中的文本和坐标（startX, startY, endX, endY）
- [ ] **T39**: 实现反向查找节点
  - 根据选中文本查询对应的思维导图节点（模糊匹配）
  - 在思维导图中高亮显示相关节点
  - 显示节点列表供用户选择（如果匹配多个）
  - 搜索算法：在 mindmap_nodes.source_text 中查找选中文本


### 6.2 集成测试
- [ ] **T35**: 测试完整解析流程
  - 上传 PDF → 调用 Mind API → 轮询状态 → 存储数据 → 前端渲染
  - 使用真实的 Mind API 服务（或 staging 环境）
- [ ] **T36**: 测试失败场景
  - 无效 PDF 文件
  - Mind API 服务不可用
  - 任务超时（> 5 分钟）

### 6.3 前端测试
- [ ] **T37**: 测试 `useMindmapTask` Hook
  - 使用 `react-hooks-testing-library`
  - Mock `api.ts` 接口
- [ ] **T38**: 测试任务状态 UI
  - 测试加载状态显示
  - 测试失败重试

### 6.4 性能测试
- [ ] **T39**: 测试并发限制
  - 同时触发 10 个解析请求
  - 验证只有 5 个并发执行
  - 验证队列按顺序处理
- [ ] **T40**: 测试大数据量处理
  - 上传 50+ MB 的 PDF（边界测试）
  - 验证超时和错误处理

## Phase 7: 文档与部署

### 7.1 文档更新
- [ ] **T41**: 更新 API 文档
  - 更新 `/mindmap/parse` 端点文档（返回 task_id）
  - 新增 `/mindmap/tasks/{task_id}` 端点文档
  - 提供完整的 OpenAPI 3.0 spec
- [ ] **T42**: 更新 `.env` 配置说明
  - 在 README.md 中添加 Mind API 配置说明
  - 提供本地开发配置示例
- [ ] **T43**: 编写部署指南
  - Mind API 服务部署要求
  - 配置环境变量步骤
  - 数据库迁移指令

### 7.2 部署与监控
- [ ] **T44**: 部署后端到 staging 环境
- [ ] **T45**: 部署前端到 staging 环境
- [ ] **T46**: 配置日志监控
  - 记录 Mind API 调用次数和响应时间
  - 监控失败率和错误类型
- [ ] **T47**: 配置告警
  - Mind API 服务不可用告警
  - 解析失败率过高告警（> 10%）

## Phase 8: 优化与迭代

### 8.1 性能优化
- [ ] **T48**: 优化轮询频率
  - 根据队列位置动态调整（pending 时 5s，processing 时 3s）
- [ ] **T49**: 添加缓存机制
  - 缓存已完成的 mindmap 数据（Redis）
  - 减少对数据库的重复查询

### 8.2 用户体验提升
- [ ] **T50**: 添加 WebSocket 通知（可选）
  - 任务完成时主动推送通知
  - 替代轮询，减少服务器压力
- [ ] **T51**: 添加批量操作
  - 批量解析工作空间中的所有论文
  - 显示批量进度（总进度 + 单篇进度）

## 任务优先级说明

**P0（关键）**: 1-7, 9-17, 22-26, 33-39 - 核心功能和基础测试
**P1（重要）**: 18-21, 27-32, 40-46 - 完整数据存储和 UI/UX 优化
**P2（可选）**: 47-51 - 监控、优化和高级功能

## 估算时间

- **Phase 1**: 2-3 天（配置和数据库）
- **Phase 2**: 3-4 天（API 重构）
- **Phase 3**: 1-2 天（数据映射）
- **Phase 4**: 2-3 天（前端任务管理）
- **Phase 5**: 3-4 天（PDF 预览）
- **Phase 6**: 2-3 天（测试）
- **Phase 7**: 1-2 天（文档与部署）

**总计**: 14-21 个工作日（3-4 周）
