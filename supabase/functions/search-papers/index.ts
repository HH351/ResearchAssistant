/// <reference types="../../types/deno.d.ts" />

// search-papers Edge Function
// 调用Semantic Scholar API检索论文（使用API Key提高速率限制）

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, GET, OPTIONS',
  'Access-Control-Max-Age': '86400',
};

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    // 1. 获取环境变量
    const supabaseUrl = Deno.env.get('SUPABASE_URL');
    const supabaseKey = Deno.env.get('SUPABASE_ANON_KEY');
    
    if (!supabaseUrl || !supabaseKey) {
      throw new Error('Missing Supabase configuration');
    }

    // 2. 验证用户身份
    const authHeader = req.headers.get('Authorization');
    if (!authHeader) {
      return new Response(
        JSON.stringify({ error: { code: 'UNAUTHORIZED', message: '未授权访问' } }),
        { status: 401, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 3. 解析请求体
    const { query, limit = 20, offset = 0 } = await req.json();

    if (!query) {
      return new Response(
        JSON.stringify({ error: { code: 'MISSING_QUERY', message: '缺少查询关键词' } }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 4. 调用Semantic Scholar API（使用API Key）
    const searchUrl = `https://api.semanticscholar.org/graph/v1/paper/search?query=${encodeURIComponent(query)}&limit=${limit}&offset=${offset}&fields=paperId,title,abstract,authors,year,venue,citationCount,externalIds`;
    
    const response = await fetch(searchUrl, {
      headers: { 
        'Accept': 'application/json',
        'x-api-key': 'ASa8gLYvamYLmREBZiXS3ObInRxhlQ28ZrDgdbZg'
      }
    });

    if (!response.ok) {
      const errorBody = await response.text();
      throw new Error(`Semantic Scholar API error: ${response.status} - ${errorBody}`);
    }

    const data = await response.json();

    // 5. 格式化数据
    const papers = (data.data || []).map((paper: any) => ({
      semantic_scholar_id: paper.paperId,
      title: paper.title,
      authors: paper.authors || [],
      abstract: paper.abstract || '',
      publication_info: {
        year: paper.year,
        venue: paper.venue || '',
      },
      citation_count: paper.citationCount || 0,
      importance_score: paper.citationCount || 0,
      pdf_url: paper.externalIds?.ArXiv 
        ? `https://arxiv.org/pdf/${paper.externalIds.ArXiv}.pdf`
        : null
    }));

    return new Response(
      JSON.stringify({ data: { papers, total: data.total || 0 } }),
      { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );

  } catch (error) {
    console.error('Search function error:', error);
    return new Response(
      JSON.stringify({ error: { code: 'SEARCH_ERROR', message: error.message } }),
      { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );
  }
});