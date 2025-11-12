# 前端 UI 规范 - 论文上传

## 能力概述

在 WorkspaceDetailPage 添加文件上传功能，支持拖拽和选择文件，显示上传进度和结果，保持与现有 UI 风格一致。

## ADDED Requirements

### Requirement: API 客户端方法
SHALL 在 src/lib/api.ts 中添加 paperAPI.upload() 方法，MUST 支持上传 PDF 文件和进度回调。

#### Scenario: paperAPI.upload() 方法实现

```gherkin
Given paperAPI 已定义
When 调用 paperAPI.upload(formData, onProgress)
And formData 包含 workspace_id 和 PDF 文件列表
And onProgress 是可选的进度回调函数
Then 发起 POST /papers/upload 请求
And 监听上传进度事件
And 调用 onProgress 回调传递进度百分比
And 返回上传结果响应
```

#### Scenario: 处理上传进度

```gherkin
Given 正在上传 3 个文件（总大小 30MB）
When 上传进行中
And 10MB 已上传
Then onProgress 回调被调用 with progress: 33
And 前端可以更新进度条显示
```

#### Scenario: 上传成功处理

```gherkin
Given 上传请求完成
And 服务器返回 200 状态码
And uploaded_count: 2, failed_count: 0
When paperAPI.upload() 返回结果
Then 解析响应数据
And 返回 UploadedPaper[] 数组
And 每个 UploadedPaper 包含完整 Paper 数据
```

#### Scenario: 上传部分失败处理

```gherkin
Given 上传请求完成
And 服务器返回 200 状态码（部分成功）
And uploaded_count: 2, failed_count: 1
When paperAPI.upload() 返回结果
Then 解析响应数据
And 返回包含 successful 和 failed 两个数组
And failed 数组包含 error 信息
```

### Requirement: 文件上传区域组件
SHALL 创建 FileUploadArea 组件，MUST 支持点击选择和拖拽上传 PDF 文件，SHALL 保持与现有 UI 风格一致。

#### Scenario: 渲染上传区域

```gherkin
Given WorkspaceDetailPage 已加载
When 用户滚动到搜索框下方
Then 显示上传区域组件
And 区域有虚线边框（border-2 border-dashed）
And 背景色为白色（bg-white）
And 有提示文字："拖拽 PDF 文件到此处或点击上传"
And 区域可点击
```

#### Scenario: 用户点击选择文件

```gherkin
Given 上传区域已渲染
When 用户点击上传区域
Then 触发隐藏的 file input
And 显示系统文件选择对话框
And 支持多文件选择
```

#### Scenario: 用户选择文件

```gherkin
Given 文件选择对话框已打开
And 用户选择了 3 个 PDF 文件
When 点击确认
Then 文件选择关闭
And onFilesSelected 回调被调用
And 回调参数包含 File[] 数组（3 个文件）
```

#### Scenario: 用户拖拽文件到上传区域

```gherkin
Given 用户从文件管理器拖拽文件
When 拖拽到上传区域上方
Then 区域视觉反馈变化（背景色改变）
And 边框高亮显示

When 用户释放鼠标（drop）
And 文件是 PDF 格式
Then 调用 onFilesSelected 回调
And 回调参数包含 File[] 数组

When 用户释放鼠标
And 文件包含非 PDF 格式
Then 显示错误消息："仅支持 PDF 文件"
And onFilesSelected 不被调用
```

### Requirement: 已选择文件列表
SHALL 显示已选择的文件列表，MUST 支持删除操作，MUST 验证文件类型和大小。

#### Scenario: 显示已选择的文件

```gherkin
Given 用户已选择 3 个文件
When 文件列表组件渲染
Then 显示 3 个文件项
And 每个文件项显示：
  - 文件名
  - 文件大小（格式化如 "2.5 MB"）
  - 删除按钮（× 图标）
```

#### Scenario: 删除已选择的文件

```gherkin
Given 文件列表显示 3 个文件
When 用户点击第 2 个文件的删除按钮
Then 该文件从列表中移除
And 列表现在显示 2 个文件
```

#### Scenario: 文件类型验证

```gherkin
Given 用户选择了文件 "document.docx"
When onFilesSelected 被调用
Then 验证文件类型（通过 file.type）
And 因为 type 不是 "application/pdf"
所以显示错误消息："document.docx 不是 PDF 文件"
And 该文件不被添加到列表
```

#### Scenario: 文件大小验证

```gherkin
Given 用户选择了文件 "large.pdf"（60MB）
And MAX_FILE_SIZE = 50MB
When onFilesSelected 被调用
Then 验证文件大小
And 因为 size > MAX_FILE_SIZE
所以显示错误消息："large.pdf 超过 50MB 大小限制"
And 该文件不被添加到列表
```

### Requirement: 上传进度组件
SHALL 显示上传进度条，MUST 包括总体进度和每个文件的状态，SHALL 提供实时反馈。

#### Scenario: 显示上传进度条

```gherkin
Given 用户已点击上传按钮
And 正在上传 2 个文件（总大小 20MB）
When 上传开始
Then 显示进度条组件
And 显示总体进度（0%）

When 5MB 已上传
Then 进度条更新到 25%
And 显示文字 "正在上传: 25%"
```

#### Scenario: 显示每个文件的状态

```gherkin
Given 正在上传 3 个文件
When 上传进行中
Then 显示三个文件项
And 每个文件项显示：
  - 文件名
  - 状态指示器（等待/上传中/成功/失败）
  - 如果是上传中，显示该文件的进度条
```

#### Scenario: 文件上传完成

```gherkin
Given 文件 "paper1.pdf" 上传完成
When 服务器返回成功响应
Then 该文件状态更新为 "成功"
And 显示绿色对勾图标

Given 文件 "paper2.pdf" 上传失败
When 服务器返回错误
Then 该文件状态更新为 "失败"
And 显示红色错误图标
And 显示错误消息
```

### Requirement: 上传按钮和触发
SHALL 实现上传按钮，MUST 根据文件选择状态启用/禁用，SHALL 点击后触发上传流程。

#### Scenario: 上传按钮状态

```gherkin
Given 没有文件被选择
When 检查上传按钮
Then 按钮文本为 "请选择文件"
And 按钮处于禁用状态

Given 用户已选择文件
When 检查上传按钮
Then 按钮文本为 "上传 (3)"
And 按钮处于启用状态
```

#### Scenario: 触发上传

```gherkin
Given 用户已选择 2 个文件
And 上传按钮已启用
When 用户点击上传按钮
Then 调用 handleUpload 函数
And 构建 FormData:
  - workspace_id: "workspace-123"
  - file1: File 对象（paper1.pdf）
  - file2: File 对象（paper2.pdf）
And 调用 paperAPI.upload(formData, onProgress)
And 显示进度组件
```

### Requirement: 与 WorkspaceDetailPage 集成
SHALL 在 WorkspaceDetailPage 中集成文件上传功能，SHALL 与现有搜索框并列显示，MUST 上传成功后刷新论文列表。

#### Scenario: 在 WorkspaceDetailPage 添加文件上传区域

```gherkin
Given WorkspaceDetailPage 组件已加载
And 搜索框已显示在顶部
When 页面渲染完成
Then 在搜索框下方显示 "或" 分隔文字
And 显示文件上传区域组件
And 显示上传按钮
```

#### Scenario: 上传成功后刷新论文列表

```gherkin
Given 上传请求完成
And uploaded_count: 2
When paperAPI.upload() 返回结果
Then 调用 loadPapers() 函数
And 重新加载工作区论文列表
And 新上传的论文出现在列表顶部
```

#### Scenario: 上传错误提示

```gherkin
Given 上传过程中发生错误
And 错误信息是 "服务器错误：无法解析 PDF"
When 错误被捕获
Then 设置 errorMessage 状态
And 在页面顶部显示错误提示组件
And 错误提示包含错误图标（AlertCircle）
And 错误提示显示完整错误消息
And 显示关闭按钮
```

#### Scenario: 显示上传总结

```gherkin
Given 上传完成
And 2 个文件成功，1 个文件失败
Then 显示总结消息：
  "上传完成：2 个成功，1 个失败"
And 点击消息后查看详细错误信息
```

### Requirement: 空状态和提示
SHALL 更新工作区空状态提示文本，MUST 告知用户可以使用搜索或上传功能添加论文。

#### Scenario: 工作区没有论文时的空状态

```gherkin
Given 工作区没有任何论文
When WorkspaceDetailPage 渲染
Then 在已保存论文区域显示空状态
And 显示文本 "使用上方搜索框检索论文或上传 PDF 文件"
And 文本风格与现有设计一致
```

### Requirement: 响应式设计和移动端适配
SHALL 确保上传功能在移动设备上正常工作，MUST 自动调整布局和组件大小。

#### Scenario: 在移动设备上显示

```gherkin
Given 用户在手机（宽度 < 768px）上访问
When WorkspaceDetailPage 渲染
Then 上传区域宽度自适应屏幕
And 文件列表垂直排列
And 按钮大小适合触摸（最小 44px）

When 上传进度显示
Then 进度条宽度 100%
And 文件状态垂直堆叠
```

## MODIFIED Requirements

### Requirement: 更新 API 类型定义
MUST 在 src/lib/api.ts 中添加上传相关的 TypeScript 类型定义，MUST 支持类型安全的开发。

#### Scenario: 在 src/lib/api.ts 中添加类型

```gherkin
Given src/lib/api.ts 已存在
When 添加 uploadPaper 函数类型定义
Then 定义接口 UploadPaperRequest
And 定义接口 UploadPaperResponse
And 定义接口 PaperUploadProgress
And uploadPaper 函数返回 Promise<PaperUploadResult>
```

#### Scenario: 更新 Paper 接口

```gherkin
Given src/lib/api.ts 中已定义 Paper 接口
When 检查接口定义
Then 确认 pdf_storage_url 字段已存在
And 确认字段类型为可选 string
```

## 技术实现细节

### 组件结构

```
WorkspaceDetailPage.tsx
├── 搜索框区域（现有）
├── "或" 分隔
├── 文件上传区域
│   ├── FileUploadArea（组件）
│   │   ├── 拖拽区域
│   │   ├── 隐藏的 file input
│   │   └── 文件验证逻辑
│   ├── 已选择文件列表（组件）
│   │   └── 文件项 × N
│   └── 上传按钮
├── 上传进度组件（可选显示）
│   └── 每个文件的状态
└── 已保存论文列表（现有）
```

### 样式规范

使用现有设计系统：

- 颜色：
  - 主色：primary-500（蓝色）
  - 文字：neutral-900（黑色）
  - 边框：neutral-200（浅灰）
  - 错误：red-600
  - 成功：emerald-600

- 间距：
  - 容器内边距：p-6
  - 元素间距：space-y-4 或 space-x-4
  - 外边距：mb-6, mt-6

- 字体：
  - 标题：text-body-l
  - 正文：text-body
  - 小字：text-small, text-caption

- 阴影：shadow-sm, hover:shadow-md

### File Size 格式化

```typescript
function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}
```

### 错误消息映射

| 错误场景 | 显示的消息 |
|----------|-----------|
| 文件不是 PDF | "{filename} 不是 PDF 文件" |
| 文件太大 | "{filename} 超过 {MAX_FILE_SIZE}MB 大小限制" |
| 上传失败 | "上传失败：{error.message}" |
| 解析失败 | "PDF 解析失败：{error}" |
| 网络错误 | "网络错误，请检查连接" |

### 性能考虑

- 文件验证在前端进行（快速反馈）
- 拖放区域使用拖放 API（不阻塞主线程）
- 进度更新使用 requestAnimationFrame（避免频繁重绘）
- 大文件列表使用虚拟滚动（如果 > 50 个文件）

### 无障碍考虑

- 上传区域可键盘访问（Tab 键聚焦，Enter/Space 触发）
- 进度条有 aria-live 属性（屏幕朗读器读取更新）
- 错误消息有 role="alert"（屏幕朗读器立即朗读）
- 所有图标有 aria-hidden 或 aria-label
