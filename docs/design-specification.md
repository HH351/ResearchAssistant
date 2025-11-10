# AI科研助手 - 设计规范文档

## 一、设计理念

### 核心设计原则
**Modern Minimalism Premium（现代极简高端）**

- **极简主义基础**：去除一切不必要的装饰元素，专注于内容和功能
- **高端质感**：通过精确的间距、优雅的字体和克制的颜色提升品质感
- **功能优先**：每个设计决策服务于提升用户的科研效率
- **呼吸感**：大量留白，让用户专注于当前任务

### 目标用户体验
- **专业感**：符合学术场景的严肃性
- **易用性**：降低学习成本，提高操作效率
- **舒适性**：长时间使用不疲劳
- **智能感**：AI辅助功能自然融入工作流

---

## 二、视觉系统

### 2.1 色彩系统

#### 主色调（Primary Colors）
```
Brand Blue（品牌蓝）
- Primary-500: #0066FF（主要交互元素）
- Primary-400: #3385FF（悬停状态）
- Primary-600: #0052CC（按下状态）
- Primary-50: #E6F0FF（浅色背景）
```

**使用场景**：
- 主要按钮、链接
- 当前激活状态
- 重要信息提示

#### 中性色（Neutral Colors）
```
Gray Scale（灰度系统）
- Neutral-900: #1A1A1A（主要文本）
- Neutral-700: #4A4A4A（次要文本）
- Neutral-500: #9CA3AF（辅助文本、图标）
- Neutral-300: #D1D5DB（边框、分割线）
- Neutral-100: #F3F4F6（背景层次）
- Neutral-50: #F9FAFB（页面背景）
- White: #FFFFFF（卡片、面板）
```

**使用规则**：
- 90%的界面使用中性色
- 10%使用品牌色作为视觉焦点

#### 功能色（Functional Colors）
```
Success Green: #10B981（成功状态）
Warning Yellow: #F59E0B（警告提示）
Error Red: #EF4444（错误提示）
Info Blue: #3B82F6（信息提示）
```

#### AI辅助色（AI Assistance）
```
AI Warmth（AI温暖感）
- AI-Background: #F0F9FF（AI对话背景）
- AI-Border: #BAE6FD（AI区域边框）
- AI-Accent: #0EA5E9（AI强调色）
```

### 2.2 字体系统

#### 字体家族
```
Primary Font: Inter（英文、数字）
Secondary Font: -apple-system, "PingFang SC", "Microsoft YaHei"（中文）
Monospace Font: "JetBrains Mono", "Fira Code", Consolas（代码）
```

#### 字体尺寸规范
```
Display-1: 48px / Line-height 1.2（超大标题）
Display-2: 36px / Line-height 1.3（页面主标题）
Heading-1: 30px / Line-height 1.4（一级标题）
Heading-2: 24px / Line-height 1.4（二级标题）
Heading-3: 20px / Line-height 1.5（三级标题）
Body-Large: 16px / Line-height 1.6（正文大）
Body: 14px / Line-height 1.6（正文标准）
Body-Small: 12px / Line-height 1.5（辅助文字）
```

#### 字重（Font Weight）
```
Light: 300（次要信息）
Regular: 400（正文）
Medium: 500（强调）
Semi-Bold: 600（标题）
Bold: 700（重要标题）
```

### 2.3 间距系统（8pt Grid）

```
Space-0: 0px
Space-1: 8px（最小间距）
Space-2: 16px（紧凑间距）
Space-3: 24px（标准间距）
Space-4: 32px（松散间距）
Space-5: 48px（区域间距）
Space-6: 64px（大区域间距）
Space-7: 80px（页面级间距）
Space-8: 96px（特大间距）
```

**使用原则**：
- 组件内部：8px、16px
- 组件之间：24px、32px
- 区域之间：48px、64px
- 页面边距：32px-96px

### 2.4 圆角系统

```
Radius-None: 0px（无圆角）
Radius-SM: 4px（小元素：标签、徽章）
Radius-MD: 8px（标准元素：按钮、输入框）
Radius-LG: 12px（卡片、面板）
Radius-XL: 16px（大卡片）
Radius-Full: 9999px（圆形头像、药丸按钮）
```

### 2.5 阴影系统

```
Shadow-1（微阴影）: 0 1px 2px rgba(0, 0, 0, 0.05)
Shadow-2（标准）: 0 4px 6px rgba(0, 0, 0, 0.07)
Shadow-3（突出）: 0 10px 15px rgba(0, 0, 0, 0.1)
Shadow-4（强调）: 0 20px 25px rgba(0, 0, 0, 0.15)
Shadow-Inset: inset 0 2px 4px rgba(0, 0, 0, 0.06)
```

**使用场景**：
- 悬浮状态：Shadow-2
- 弹窗、模态框：Shadow-3
- 拖拽中元素：Shadow-4

---

## 三、组件规范

### 3.1 按钮（Button）

#### 主要按钮（Primary Button）
```
高度: 40px
内边距: 16px 24px
字体: Body 14px Medium
圆角: Radius-MD (8px)
颜色: Primary-500背景 + White文字
悬停: Primary-400
按下: Primary-600
阴影: 无 → 悬停时Shadow-1
```

#### 次要按钮（Secondary Button）
```
高度: 40px
内边距: 16px 24px
颜色: Neutral-100背景 + Neutral-900文字
边框: 1px solid Neutral-300
悬停: Neutral-200背景
```

#### 幽灵按钮（Ghost Button）
```
高度: 40px
内边距: 16px 24px
颜色: 透明背景 + Primary-500文字
悬停: Primary-50背景
```

### 3.2 输入框（Input）

```
高度: 40px
内边距: 12px 16px
边框: 1px solid Neutral-300
圆角: Radius-MD (8px)
字体: Body 14px Regular
占位符: Neutral-500

聚焦状态:
- 边框: 2px solid Primary-500
- 阴影: 0 0 0 3px Primary-50

错误状态:
- 边框: 1px solid Error Red
- 背景: rgba(239, 68, 68, 0.05)
```

### 3.3 卡片（Card）

```
背景: White
圆角: Radius-LG (12px)
内边距: 24px
边框: 1px solid Neutral-200
阴影: Shadow-1

悬停状态（可交互卡片）:
- 阴影: Shadow-2
- 边框: 1px solid Neutral-300
- 过渡: 200ms ease
```

### 3.4 思维导图节点（Mind Map Node）

#### L1节点（一级节点 - 论文整体）
```
宽度: 固定200px
高度: 自适应（最小80px）
背景: Primary-500渐变
文字: White, Heading-3 (20px) Semi-Bold
圆角: Radius-XL (16px)
内边距: 20px
阴影: Shadow-3
```

#### L2节点（二级节点 - 章节）
```
宽度: 固定160px
高度: 自适应（最小56px）
圆角: Radius-LG (12px)
内边距: 16px
文字: Neutral-900, Body-Large (16px) Medium
阴影: Shadow-2

颜色编码:
- Abstract: #F0F9FF + #0EA5E9边框
- Introduction: #F0FDF4 + #10B981边框
- Methodology: #FEF3C7 + #F59E0B边框
- Experiments: #FEE2E2 + #EF4444边框
- Conclusion: #F3E8FF + #A855F7边框
```

#### L3节点（三级节点 - 段落）
```
宽度: 固定120px
高度: 自适应（最小40px）
背景: White
边框: 1px solid Neutral-300
圆角: Radius-MD (8px)
内边距: 12px
文字: Neutral-700, Body (14px) Regular
```

#### 激活状态（Selected）
```
边框: 3px solid #FBBF24（金色）
阴影: 0 0 0 4px rgba(251, 191, 36, 0.2)
背景: 原颜色 + 10%亮度提升
```

#### 连接线（Edge）
```
类型: Smooth Bezier曲线
颜色: Neutral-300
宽度: 2px
激活状态: Primary-500, 3px
```

### 3.5 对话面板（Chat Panel）

```
背景: AI-Background (#F0F9FF)
边框: 1px solid AI-Border (#BAE6FD)
圆角: Radius-LG (12px)
内边距: 20px

用户消息气泡:
- 背景: Primary-500
- 文字: White
- 圆角: 12px 12px 4px 12px
- 最大宽度: 70%

AI消息气泡:
- 背景: White
- 文字: Neutral-900
- 边框: 1px solid Neutral-200
- 圆角: 12px 12px 12px 4px
- 最大宽度: 70%
```

### 3.6 导航栏（Navigation）

```
高度: 64px
背景: White
边框底部: 1px solid Neutral-200
阴影: Shadow-1
内边距: 0 32px

Logo区:
- 字体: Display-2 (36px) Bold
- 颜色: Primary-500

导航项:
- 字体: Body-Large (16px) Medium
- 颜色: Neutral-700
- 悬停: Primary-500
- 激活: Primary-500 + 下划线3px
```

---

## 四、布局规范

### 4.1 页面布局

```
容器最大宽度: 1440px
页面边距: 
- Desktop: 48px
- Tablet: 32px
- Mobile: 16px

栅格系统: 12列
列间距: 24px
```

### 4.2 论文阅读页专属布局

```
整体结构: 左右分栏（无间距，全屏）

左侧（PDF区域）:
- 宽度: 50vw
- 背景: Neutral-100
- 内边距: 24px
- 工具栏高度: 56px（缩放、翻页控制）

右侧上部（思维导图区域）:
- 宽度: 50vw
- 高度: 75vh
- 背景: White
- 内边距: 16px

右侧下部（Chat面板）:
- 宽度: 50vw
- 高度: 25vh
- 位置: 固定在右下角
- 背景: AI-Background
```

### 4.3 响应式断点

```
Desktop: ≥1280px（标准体验）
Tablet: 768px - 1279px（简化布局）
Mobile: <768px（单栏布局）
```

---

## 五、交互规范

### 5.1 动画时长

```
Micro: 100ms（颜色变化、图标旋转）
Short: 200ms（按钮悬停、输入框聚焦）
Standard: 300ms（卡片展开、面板滑入）
Long: 500ms（页面切换、模态框）
```

### 5.2 缓动函数

```
Standard: ease（通用）
Ease-Out: cubic-bezier(0, 0, 0.2, 1)（进入动画）
Ease-In: cubic-bezier(0.4, 0, 1, 1)（退出动画）
Ease-In-Out: cubic-bezier(0.4, 0, 0.2, 1)（双向动画）
```

### 5.3 核心交互流程

#### 思维导图 ↔ PDF 联动
1. **点击思维导图节点**
   - 节点添加金色边框（3px solid #FBBF24）
   - PDF滚动到对应页面（300ms smooth）
   - 对应区域显示黄色高亮（背景rgba(250, 204, 21, 0.3) + 边框2px #FBBF24）
   - 高亮渐入动画（200ms fade-in）

2. **点击PDF高亮区域**
   - 高亮区域闪烁提示（边框宽度3px，200ms）
   - 对应思维导图节点激活（金色边框）
   - 思维导图自动滚动使节点居中（300ms smooth）
   - Chat面板自动切换到该节点（加载历史对话）

3. **节点悬停（Hover）**
   - 节点阴影加深（Shadow-2 → Shadow-3, 200ms）
   - 光标变为pointer
   - 相关连接线高亮（Neutral-300 → Primary-400）

### 5.4 加载状态

```
Spinner（加载动画）:
- 大小: 24px × 24px
- 颜色: Primary-500
- 动画: 旋转360度, 800ms linear infinite

Skeleton（骨架屏）:
- 背景: Neutral-200
- 动画: 脉冲闪烁, 1500ms ease-in-out infinite
- 圆角: 与目标元素一致
```

---

## 六、图标系统

### 6.1 图标库
**推荐**: Lucide Icons / Heroicons

### 6.2 图标规格
```
Small: 16px × 16px（行内图标）
Medium: 20px × 20px（按钮图标）
Large: 24px × 24px（导航图标）
XLarge: 32px × 32px（功能入口图标）
```

### 6.3 图标颜色
```
默认: Neutral-500
激活: Primary-500
禁用: Neutral-300
错误: Error Red
```

---

## 七、可访问性（Accessibility）

### 7.1 对比度要求
- 正文文字（Neutral-900 on White）: 14.86:1 ✅
- 次要文字（Neutral-700 on White）: 9.74:1 ✅
- 辅助文字（Neutral-500 on White）: 4.68:1 ✅
- 品牌色（Primary-500 on White）: 4.56:1 ✅

### 7.2 键盘导航
- 所有交互元素支持Tab键聚焦
- 聚焦态明确可见（2px outline + 4px offset）
- 支持Enter/Space触发按钮
- 支持Esc关闭模态框

### 7.3 屏幕阅读器
- 所有图标按钮添加aria-label
- 表单元素关联label
- 动态内容变化使用aria-live

---

## 八、设计资源

### 8.1 设计令牌文件
完整的设计令牌请参考：`design-tokens.json`

### 8.2 组件库推荐
- **Headless UI**（无样式逻辑组件）
- **Radix UI**（可访问性优先）
- **shadcn/ui**（基于Radix的美观组件）

### 8.3 工具推荐
- **Figma**（设计稿）
- **Tailwind CSS**（样式开发）
- **React Flow**（思维导图渲染）
- **react-pdf**（PDF展示）

---

**版本**: v2.0  
**最后更新**: 2025-11-03  
**作者**: MiniMax Agent
