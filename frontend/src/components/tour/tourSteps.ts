/**
 * Tour 步骤配置数据
 */

import { TourStep, TourConfig } from './types';

// ========================================
// 工作区详情页（搜索页）引导步骤
// ========================================

export const workspaceDetailSteps: TourStep[] = [
  {
    id: 'workspace-welcome',
    target: '',
    title: '🔬 欢迎使用 Research Assistant',
    content: '这是你的研究工作台，可以搜索学术论文、管理文献、生成思维导图。让我们花 30 秒了解核心功能。',
    placement: 'center',
  },
  {
    id: 'workspace-search',
    target: '[data-tour="search-input"]',
    title: '🔍 智能论文搜索',
    content: '输入关键词，AI 会帮你从学术数据库中找到最相关的论文。支持自然语言描述研究方向。',
    tip: '试试输入: "transformer attention mechanism" 或 "深度学习图像分割"',
    placement: 'bottom',
    spotlightPadding: 12,
  },
  {
    id: 'workspace-advanced-search',
    target: '[data-tour="advanced-search-btn"]',
    title: '⚙️ 高级搜索选项',
    content: '点击展开高级筛选，可以按期刊/会议、时间范围、引用数等条件精确检索论文。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
  {
    id: 'workspace-papers-list',
    target: '[data-tour="papers-list"]',
    title: '📚 已保存论文',
    content: '你保存的论文会显示在这里。点击任意论文卡片即可开始阅读，AI 会自动生成思维导图帮助理解。',
    placement: 'right',
    spotlightPadding: 16,
  },
  {
    id: 'workspace-upload',
    target: '[data-tour="upload-btn"]',
    title: '📤 上传本地 PDF',
    content: '除了搜索，你也可以直接上传本地 PDF 文件，快速导入已有的文献资料。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
];

export const workspaceDetailTourConfig: TourConfig = {
  id: 'workspace-detail',
  steps: workspaceDetailSteps,
};

// ========================================
// 论文阅读页引导步骤
// ========================================

export const paperReadingSteps: TourStep[] = [
  {
    id: 'reading-welcome',
    target: '',
    title: '📖 论文阅读工作台',
    content: '这是论文深度阅读界面，集成了 PDF 阅读、AI 思维导图、智能对话等功能。让我来介绍各个区域。',
    placement: 'center',
  },
  {
    id: 'reading-pdf',
    target: '[data-tour="pdf-viewer"]',
    title: '📄 PDF 阅读区',
    content: '左侧是论文原文，支持滚轮缩放、页码跳转。彩色标注区域对应思维导图中的节点，点击可快速定位。',
    tip: '试试点击 PDF 中的彩色高亮区域',
    placement: 'right',
    spotlightPadding: 12,
  },
  {
    id: 'reading-mindmap',
    target: '[data-tour="mindmap-area"]',
    title: '🗺️ AI 思维导图',
    content: 'AI 自动解析论文结构，生成可视化思维导图。点击节点查看详情，拖拽和滚轮可自由浏览。',
    tip: '点击节点会高亮 PDF 中对应的内容位置',
    placement: 'left',
    spotlightPadding: 12,
  },
  {
    id: 'reading-summary',
    target: '[data-tour="summary-buttons"]',
    title: '📝 智能摘要',
    content: '选择不同风格生成论文摘要：博客风格通俗易懂，新手入门解释背景知识，专业学术保留术语精准。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
  {
    id: 'reading-chat',
    target: '[data-tour="chat-toggle"]',
    title: '💬 AI 对话助手',
    content: '点击打开 AI 对话面板，可以针对论文内容提问。选中思维导图节点后，对话会自动关联该节点的上下文。',
    tip: '试试问: "这篇论文的主要贡献是什么？"',
    placement: 'left',
    spotlightPadding: 8,
  },
  {
    id: 'reading-idea',
    target: '[data-tour="idea-toggle"]',
    title: '💡 研究创意生成',
    content: 'AI 基于论文内容，为你生成潜在的研究方向和创新点，激发科研灵感。',
    placement: 'left',
    spotlightPadding: 8,
  },
];

export const paperReadingTourConfig: TourConfig = {
  id: 'paper-reading',
  steps: paperReadingSteps,
};

// ========================================
// 工作区列表页引导步骤（可选）
// ========================================

export const workspacesListSteps: TourStep[] = [
  {
    id: 'workspaces-welcome',
    target: '',
    title: '📂 工作区管理',
    content: '工作区帮助你按项目或主题组织论文。每个工作区是独立的研究空间，可以存放相关的论文和笔记。',
    placement: 'center',
  },
  {
    id: 'workspaces-create',
    target: '[data-tour="create-workspace-btn"]',
    title: '➕ 创建新工作区',
    content: '点击创建你的第一个工作区，为不同的研究课题建立独立空间。',
    placement: 'bottom',
    spotlightPadding: 8,
  },
];

export const workspacesListTourConfig: TourConfig = {
  id: 'workspaces-list',
  steps: workspacesListSteps,
};

// ========================================
// 导出所有配置
// ========================================

export const allTourConfigs = {
  'workspace-detail': workspaceDetailTourConfig,
  'paper-reading': paperReadingTourConfig,
  'workspaces-list': workspacesListTourConfig,
};

export type TourId = keyof typeof allTourConfigs;
