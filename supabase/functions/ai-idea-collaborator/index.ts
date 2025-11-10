// ai-idea-collaborator Edge Function
// AI协同生成研究想法

Deno.serve(async (req) => {
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Max-Age': '86400',
  };

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    const { papers, research_interest } = await req.json();

    if (!papers || !Array.isArray(papers) || papers.length === 0) {
      return new Response(
        JSON.stringify({ error: { code: 'MISSING_PAPERS', message: '请至少选择一篇论文作为基础' } }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 模拟AI生成的3个候选Idea
    const ideas = [
      {
        title: '基于多模态学习的论文理解系统',
        description: '结合视觉和文本信息，使用多模态Transformer架构，提升对论文图表和公式的理解能力。',
        methodology: '1. 使用LayoutLM提取文档结构\n2. 融合图像编码器处理图表\n3. 设计跨模态注意力机制',
        novelty_score: 4,
        feasibility_score: 3
      },
      {
        title: '层级化知识图谱构建方法',
        description: '从论文中自动提取实体和关系，构建多层级的知识图谱，支持从宏观到微观的知识导航。',
        methodology: '1. 使用NER识别专业术语\n2. 应用关系抽取算法\n3. 构建层级化图结构',
        novelty_score: 3,
        feasibility_score: 4
      },
      {
        title: '个性化论文推荐系统',
        description: '基于用户阅读历史和研究兴趣，使用协同过滤和内容分析相结合的方法，推荐相关论文。',
        methodology: '1. 构建用户-论文交互矩阵\n2. 使用BERT编码论文语义\n3. 设计混合推荐算法',
        novelty_score: 2,
        feasibility_score: 5
      }
    ];

    return new Response(
      JSON.stringify({ 
        data: { 
          ideas,
          message: '这是示例Idea。实际部署中，此处会调用LLM API根据您选择的论文和研究兴趣生成定制化的研究想法。'
        } 
      }),
      { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );

  } catch (error) {
    return new Response(
      JSON.stringify({ error: { code: 'IDEA_ERROR', message: error.message } }),
      { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );
  }
});
