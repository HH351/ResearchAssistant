// parse-pdf-to-mindmap Edge Function
// 下载PDF → 上传到Storage → 调用MinerU API → 解析结构 → 插入数据库

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.39.3';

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
    const { paper_id, pdf_url } = await req.json();

    if (!paper_id || !pdf_url) {
      return new Response(
        JSON.stringify({ error: { code: 'MISSING_PARAMS', message: '缺少paper_id或pdf_url' } }),
        { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 初始化Supabase客户端
    const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
    const supabaseKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
    const supabase = createClient(supabaseUrl, supabaseKey);

    // MinerU API Token
    const mineruToken = 'eyJ0eXBlIjoiSldUIiwiYWxnIjoiSFM1MTIifQ.eyJqdGkiOiI5MzYwMDM3NiIsInJvbCI6IlJPTEVfUkVHSVNURVIiLCJpc3MiOiJPcGVuWExhYiIsImlhdCI6MTc2MTgzNDQyMCwiY2xpZW50SWQiOiJsa3pkeDU3bnZ5MjJqa3BxOXgydyIsInBob25lIjoiIiwib3BlbklkIjpudWxsLCJ1dWlkIjoiODE5NzQyNDEtN2Q4Mi00OWFkLWI3ZTEtMTBmZWQyMDRlODVmIiwiZW1haWwiOiJ3dWp3OTdAbWFpbDIuc3lzdS5lZHUuY24iLCJleHAiOjE3NjMwNDQwMjB9.wBzS1G6TPVnbUO_1sRjnJ4qFmEsjirQYK1S6KR7MDhM2PD_kiC2yVzJ6LbqXngqujRLAU6O5Lx9dMvMnvuL_eA';

    // 步骤1: 下载PDF
    console.log('Downloading PDF from:', pdf_url);
    const pdfResponse = await fetch(pdf_url);
    if (!pdfResponse.ok) {
      throw new Error(`Failed to download PDF: ${pdfResponse.status}`);
    }
    const pdfBlob = await pdfResponse.blob();

    // 步骤2: 上传PDF到Supabase Storage
    console.log('Uploading PDF to Supabase Storage...');
    const fileName = `pdfs/${paper_id}.pdf`;
    const { data: uploadData, error: uploadError } = await supabase.storage
      .from('papers')
      .upload(fileName, pdfBlob, {
        contentType: 'application/pdf',
        upsert: true
      });

    if (uploadError) {
      throw new Error(`Upload error: ${uploadError.message}`);
    }

    // 获取公开URL
    const { data: urlData } = supabase.storage
      .from('papers')
      .getPublicUrl(fileName);
    const publicUrl = urlData.publicUrl;

    console.log('PDF uploaded, public URL:', publicUrl);

    // 更新papers表的pdf_storage_url
    await supabase
      .from('papers')
      .update({ pdf_storage_url: publicUrl })
      .eq('id', paper_id);

    // 步骤3: 调用MinerU API创建解析任务
    console.log('Calling MinerU API...');
    const createTaskResponse = await fetch('https://mineru.net/api/v4/extract/task', {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${mineruToken}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        url: publicUrl,
        enable_formula: true
      })
    });

    if (!createTaskResponse.ok) {
      throw new Error(`MinerU API error: ${createTaskResponse.status}`);
    }

    const taskData = await createTaskResponse.json();
    const taskId = taskData.task_id;
    console.log('Task created, ID:', taskId);

    // 步骤4: 轮询获取解析结果（最多90次，每次3秒）
    let result: any = null;
    for (let i = 0; i < 90; i++) {
      await new Promise(resolve => setTimeout(resolve, 3000));
      
      const resultResponse = await fetch(
        `https://mineru.net/api/v4/extract/result/${taskId}`,
        {
          headers: { 'Authorization': `Bearer ${mineruToken}` }
        }
      );

      if (resultResponse.ok) {
        result = await resultResponse.json();
        if (result.status === 'completed') {
          console.log('MinerU parsing completed');
          break;
        }
      }
    }

    if (!result || result.status !== 'completed') {
      // 降级方案：使用标准5节点结构
      console.log('MinerU timeout, using fallback structure');
      const fallbackNodes = [
        { level: 1, title: '论文整体', content: '', parent_id: null, page_number: 1, bounding_box: null },
        { level: 2, title: 'Abstract', content: '', page_number: 1, bounding_box: null },
        { level: 2, title: 'Introduction', content: '', page_number: 1, bounding_box: null },
        { level: 2, title: 'Methodology', content: '', page_number: 2, bounding_box: null },
        { level: 2, title: 'Experiments', content: '', page_number: 3, bounding_box: null },
        { level: 2, title: 'Conclusion', content: '', page_number: 4, bounding_box: null }
      ];

      const { data: rootNode } = await supabase
        .from('mindmap_nodes')
        .insert({
          paper_id,
          level: 1,
          node_type: 'root',
          title: '论文整体',
          content: '',
          page_number: 1
        })
        .select()
        .single();

      for (const node of fallbackNodes.slice(1)) {
        await supabase
          .from('mindmap_nodes')
          .insert({
            paper_id,
            level: node.level,
            node_type: 'section',
            title: node.title,
            content: node.content,
            parent_node_id: rootNode.id,
            page_number: node.page_number
          });
      }

      return new Response(
        JSON.stringify({ data: { message: 'Fallback structure created', pdf_storage_url: publicUrl } }),
        { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    // 步骤5: 解析MinerU结果并插入数据库
    console.log('Inserting mindmap nodes...');
    
    // 创建根节点
    const { data: rootNode, error: rootError } = await supabase
      .from('mindmap_nodes')
      .insert({
        paper_id,
        level: 1,
        node_type: 'root',
        title: '论文整体',
        content: '',
        page_number: 1
      })
      .select()
      .single();

    if (rootError) {
      throw new Error(`Root node creation error: ${rootError.message}`);
    }

    // 提取章节和段落节点
    const nodes = [];
    for (const page of result.pages || []) {
      for (const element of page.elements || []) {
        if (element.type === 'section' && element.title) {
          nodes.push({
            paper_id,
            level: 2,
            node_type: 'section',
            title: element.title.slice(0, 500),
            content: (element.text || '').slice(0, 5000),
            summary: (element.text || '').slice(0, 200),
            parent_node_id: rootNode.id,
            page_number: page.page_number,
            bounding_box: element.bounding_box || null
          });
        }
      }
    }

    if (nodes.length > 0) {
      const { error: nodesError } = await supabase
        .from('mindmap_nodes')
        .insert(nodes);

      if (nodesError) {
        console.error('Nodes insertion error:', nodesError);
      }
    }

    return new Response(
      JSON.stringify({ 
        data: { 
          message: 'Success', 
          nodes_created: nodes.length + 1,
          pdf_storage_url: publicUrl
        } 
      }),
      { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );

  } catch (error) {
    console.error('Parse error:', error);
    return new Response(
      JSON.stringify({ error: { code: 'PARSE_ERROR', message: error.message } }),
      { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );
  }
});
