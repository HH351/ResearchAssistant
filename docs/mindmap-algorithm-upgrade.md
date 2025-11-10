# 思维导图生成算法升级方案

## 📊 当前算法 vs ebook-to-mindmap 算法对比

### 当前算法（MinerU 直接提取）
**流程：**
1. 上传 PDF → MinerU API 解析
2. 提取章节结构（基于 section 类型）
3. 直接存储节点 + bounding_box + page_number

**优点：**
- ✅ 保留 PDF 原文位置信息（bounding_box）
- ✅ 支持双向联动高亮
- ✅ 简单直接，无需 LLM

**缺点：**
- ❌ 结构固定，无法智能重组
- ❌ 缺乏层级优化
- ❌ 无标签分类（核心、案例、实践、金句）
- ❌ 无总结节点
- ❌ 无关键信息提炼

### ebook-to-mindmap 算法（LLM 智能生成）
**流程：**
1. 上传电子书 → 提取文本内容
2. LLM 分析内容并生成思维导图 JSON
3. 支持层级优化、标签、总结、箭头连接

**优点：**
- ✅ 智能层级分类
- ✅ 支持标签（核心、案例、实践、金句）
- ✅ 支持总结节点（Summary）
- ✅ 支持箭头连接（Arrow）
- ✅ 自动添加 emoji
- ✅ 提取金句

**缺点：**
- ❌ 无 PDF 位置信息
- ❌ 无法与原文联动高亮
- ❌ 需要 LLM API（成本）

---

## 🎯 改进算法：混合策略

### 核心思路
**结合两者优势**：
1. **MinerU**：提取原始结构 + 坐标信息
2. **LLM**：智能重组 + 标签分类 + 总结提炼
3. **坐标映射**：将 LLM 生成的节点与原文位置关联

### 新数据结构

#### mindmap_nodes 表升级
```sql
CREATE TABLE mindmap_nodes (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  paper_id UUID REFERENCES papers(id),
  
  -- 基础信息
  node_id TEXT NOT NULL,           -- 节点ID（递增数字）
  topic TEXT NOT NULL,             -- 节点标题
  level INTEGER NOT NULL,          -- 层级（1/2/3）
  parent_id TEXT,                  -- 父节点ID
  
  -- ebook-to-mindmap 新增字段
  tags TEXT[],                     -- 标签数组：['核心', '案例', '实践', '金句']
  emoji TEXT,                      -- emoji 表情
  content TEXT,                    -- 节点详细内容
  
  -- PDF 位置信息（MinerU 提供）
  bounding_box JSONB,              -- [x1, y1, x2, y2]
  page_number INTEGER,             -- 页码
  
  -- 排序
  order_index INTEGER,             -- 同级排序
  
  created_at TIMESTAMP DEFAULT NOW()
);

-- 新增：总结节点表
CREATE TABLE mindmap_summaries (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  paper_id UUID REFERENCES papers(id),
  summary_id TEXT NOT NULL,        -- 总结ID
  label TEXT NOT NULL,             -- 总结文本
  parent_node_id TEXT NOT NULL,    -- 父节点ID
  start_index INTEGER NOT NULL,    -- 开始位置
  end_index INTEGER NOT NULL,      -- 结束位置
  created_at TIMESTAMP DEFAULT NOW()
);

-- 新增：箭头连接表
CREATE TABLE mindmap_arrows (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  paper_id UUID REFERENCES papers(id),
  arrow_id TEXT NOT NULL,          -- 箭头ID
  label TEXT NOT NULL,             -- 箭头标签（关系说明）
  from_node_id TEXT NOT NULL,      -- 起始节点ID
  to_node_id TEXT NOT NULL,        -- 目标节点ID
  delta1 JSONB,                    -- 控制点偏移 {x, y}
  delta2 JSONB,                    -- 控制点偏移 {x, y}
  bidirectional BOOLEAN DEFAULT false,  -- 是否双向
  created_at TIMESTAMP DEFAULT NOW()
);
```

### 算法流程

#### 阶段 1：MinerU 原始数据提取
```typescript
// 1. 调用 MinerU API
const mineruResult = await callMinerUAPI(pdfUrl);

// 2. 提取原始节点（带坐标）
const rawNodes = mineruResult.pages.flatMap(page =>
  page.elements
    .filter(el => el.type === 'section')
    .map(el => ({
      title: el.title,
      content: el.text,
      bounding_box: el.bounding_box,
      page_number: page.page_number
    }))
);
```

#### 阶段 2：LLM 智能重组
```typescript
// 构建提示词（参考 ebook-to-mindmap）
const prompt = `
你是一个专业的学术论文思维导图生成助手。

## 输入数据
以下是从 PDF 中提取的章节内容：

${rawNodes.map((node, idx) => `
### 章节 ${idx + 1}
标题：${node.title}
内容：${node.content}
`).join('\n')}

## 数据结构
\`\`\`typescript
interface NodeObj {
  topic: string;       // 节点标题
  id: string;          // 节点ID（使用递增数字）
  tags?: string[];     // 标签：['核心', '案例', '实践', '金句']
  emoji?: string;      // 表达节点内涵的 emoji
  children?: NodeObj[];  // 子节点
}

interface Summary {
  id: string;          // 总结ID
  label: string;       // 总结文本
  parent: string;      // 父节点ID
  start: number;       // 起始子节点索引
  end: number;         // 结束子节点索引
}
\`\`\`

## 输出格式
\`\`\`json
{
  "nodeData": NodeObj,
  "summaries": Summary[]
}
\`\`\`

## 生成规则
1. **层级优化**：不要一味使用兄弟节点，适当应用父子级别的分层
2. **标签分类**：为关键节点添加标签（核心、案例、实践、金句）
3. **总结节点**：适当添加 Summary，总结多个同父节点的子节点
4. **Emoji**：为节点添加表达其内涵的 emoji
5. **金句提取**：最后添加一个金句节点记录论文中的关键句子
6. **ID规则**：使用递增数字作为节点ID（从1开始）
7. **JSON格式**：确保输出格式正确，不要返回任何JSON以外的内容

请生成该论文的思维导图。
`;

// 调用 LLM
const llmResponse = await callLLM(prompt);
const { nodeData, summaries } = JSON.parse(llmResponse);
```

#### 阶段 3：坐标映射与存储
```typescript
// 递归处理节点树
function processNodes(
  node: NodeObj, 
  rawNodes: RawNode[], 
  parentId: string | null = null,
  level: number = 1
) {
  // 1. 查找最匹配的原始节点（基于标题相似度）
  const matchedRawNode = findBestMatch(node.topic, rawNodes);
  
  // 2. 存储节点
  await supabase.from('mindmap_nodes').insert({
    paper_id: paperId,
    node_id: node.id,
    topic: node.topic,
    level: level,
    parent_id: parentId,
    tags: node.tags,
    emoji: node.emoji,
    content: matchedRawNode?.content,
    bounding_box: matchedRawNode?.bounding_box,
    page_number: matchedRawNode?.page_number,
    order_index: 0  // 可根据需要调整
  });
  
  // 3. 递归处理子节点
  if (node.children) {
    for (const child of node.children) {
      await processNodes(child, rawNodes, node.id, level + 1);
    }
  }
}

// 存储总结
for (const summary of summaries) {
  await supabase.from('mindmap_summaries').insert({
    paper_id: paperId,
    summary_id: summary.id,
    label: summary.label,
    parent_node_id: summary.parent,
    start_index: summary.start,
    end_index: summary.end
  });
}
```

#### 阶段 4：生成箭头连接（可选）
```typescript
// 第二次 LLM 调用：生成箭头
const arrowPrompt = `
基于以下思维导图数据，添加箭头连接以显示节点间的关联关系。

思维导图数据：
${JSON.stringify(nodeData, null, 2)}

输出格式：
\`\`\`json
{
  "arrows": [
    {
      "id": "arrow1",
      "label": "关系说明",
      "from": "起始节点ID",
      "to": "目标节点ID",
      "delta1": { "x": 50, "y": 50 },
      "delta2": { "x": 50, "y": 50 },
      "bidirectional": false
    }
  ]
}
\`\`\`

规则：
1. 直接的父子关系不需要使用 Arrow 链接
2. 只添加 6 条以下 Arrow，对最关键的节点关系进行链接
`;

const arrowResponse = await callLLM(arrowPrompt);
const { arrows } = JSON.parse(arrowResponse);

// 存储箭头
for (const arrow of arrows) {
  await supabase.from('mindmap_arrows').insert({
    paper_id: paperId,
    arrow_id: arrow.id,
    label: arrow.label,
    from_node_id: arrow.from,
    to_node_id: arrow.to,
    delta1: arrow.delta1,
    delta2: arrow.delta2,
    bidirectional: arrow.bidirectional || false
  });
}
```

---

## 🚀 实施计划

### 步骤 1：数据库迁移
- 为 mindmap_nodes 表添加新字段
- 创建 mindmap_summaries 表
- 创建 mindmap_arrows 表

### 步骤 2：创建新 Edge Function
- `parse-pdf-to-mindmap-v2`
- 集成 MinerU API（阶段1）
- 集成 LLM API（阶段2、4）
- 实现坐标映射逻辑（阶段3）

### 步骤 3：前端适配
- 支持展示标签（核心、案例、实践、金句）
- 支持展示 emoji
- 支持展示总结节点（花括号显示）
- 支持箭头连接

### 步骤 4：测试与优化
- 测试不同类型论文的生成效果
- 优化坐标匹配算法
- 调整 LLM 提示词

---

## 💡 优势对比

| 特性 | 当前算法 | 新算法（混合策略） |
|------|---------|-------------------|
| PDF 位置信息 | ✅ | ✅ |
| 双向联动高亮 | ✅ | ✅ |
| 智能层级分类 | ❌ | ✅ |
| 标签分类 | ❌ | ✅ |
| 总结节点 | ❌ | ✅ |
| 箭头连接 | ❌ | ✅ |
| 金句提取 | ❌ | ✅ |
| Emoji 表情 | ❌ | ✅ |
| 成本 | 低 | 中（需LLM API） |

---

## 📝 配置需求

用户需要提供以下任一 LLM API：
- OpenAI API Key（推荐：gpt-4o-mini）
- Google Gemini API Key
- 其他兼容 OpenAI 格式的 API

可在系统设置中配置。

---

## 🔄 后续优化方向

1. **缓存机制**：相同论文不重复生成
2. **批量处理**：支持多篇论文并行生成
3. **模板选择**：支持不同学科的思维导图模板
4. **手动编辑**：允许用户调整 LLM 生成的结构
5. **导出功能**：支持导出为多种格式（PNG、SVG、Markdown）
