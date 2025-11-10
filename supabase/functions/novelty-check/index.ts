// novelty-check Edge Function
// 检查研究想法的新颖性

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
    const { idea_title, idea_description } = await req.json();

    if (!idea_title) {
      return new Response(
        JSON.stringify({ error: { code: 'MISSING_TITLE', message: '缺少想法标题' } }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 调用Semantic Scholar搜索相似论文
    const searchQuery = encodeURIComponent(idea_title);
    const searchUrl = `https://api.semanticscholar.org/graph/v1/paper/search?query=${searchQuery}&limit=10&fields=paperId,title,abstract,year,citationCount`;
    
    const response = await fetch(searchUrl, {
      headers: { 'Accept': 'application/json' }
    });

    if (!response.ok) {
      throw new Error(`Semantic Scholar API error: ${response.status}`);
    }

    const data = await response.json();
    const similarPapers = data.data || [];

    // 计算新颖性评分（简化算法）
    // 实际应使用语义相似度计算
    let noveltyScore = 5;
    if (similarPapers.length > 20) noveltyScore = 1;
    else if (similarPapers.length > 10) noveltyScore = 2;
    else if (similarPapers.length > 5) noveltyScore = 3;
    else if (similarPapers.length > 2) noveltyScore = 4;

    return new Response(
      JSON.stringify({ 
        data: { 
          novelty_score: noveltyScore,
          similar_papers: similarPapers.slice(0, 5).map((p: any) => ({
            title: p.title,
            year: p.year,
            citation_count: p.citationCount,
            abstract: p.abstract?.slice(0, 200) || ''
          })),
          message: `发现 ${similarPapers.length} 篇相关论文`
        } 
      }),
      { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );

  } catch (error) {
    return new Response(
      JSON.stringify({ error: { code: 'NOVELTY_CHECK_ERROR', message: error.message } }),
      { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );
  }
});
