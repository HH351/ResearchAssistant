/// <reference types="../../types/deno.d.ts" />

// chat-with-paper Edge Function (v4 - Streaming)
// This version implements streaming responses for a real-time chat experience.

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.39.3';

Deno.serve(async (req) => {
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
    'Access-Control-Allow-Methods': 'POST, GET, OPTIONS',
    'Access-Control-Max-Age': '86400',
  };

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    const authHeader = req.headers.get('authorization');
    if (!authHeader) {
      return new Response(
        JSON.stringify({ error: { code: 'UNAUTHORIZED', message: '未授权访问' } }),
        { status: 401, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
    const supabaseKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
    const supabase = createClient(supabaseUrl, supabaseKey, {
      auth: {
        autoRefreshToken: false,
        persistSession: false,
      },
    });

    const token = authHeader.replace('Bearer ', '');
    const { data: { user }, error: authError } = await supabase.auth.getUser(token);
    
    if (authError || !user) {
      return new Response(
        JSON.stringify({ error: { code: 'INVALID_TOKEN', message: '无效的认证令牌' } }),
        { status: 401, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    const userId = user.id;

    if (req.method === 'GET') {
      // GET logic remains for fetching chat history
      const url = new URL(req.url);
      const sessionId = url.searchParams.get('session_id');

      if (!sessionId) {
        return new Response(
          JSON.stringify({ error: { code: 'MISSING_PARAMS', message: '缺少 session_id' } }),
          { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
        );
      }

      const { data: conversations, error: queryError } = await supabase
        .from('conversations')
        .select('*')
        .eq('session_id', sessionId)
        .eq('user_id', userId)
        .order('created_at', { ascending: true });

      if (queryError) throw queryError;

      return new Response(
        JSON.stringify({ data: conversations }),
        { headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
      );
    }

    if (req.method === 'POST') {
      const { paper_id, node_id, question, context, conversation_type = 'qa', session_id, generate_title } = await req.json();

      if (!paper_id || !question || !session_id) {
        return new Response(
          JSON.stringify({ error: { code: 'MISSING_PARAMS', message: '缺少 paper_id, question, 或 session_id' } }),
          { status: 400, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
        );
      }

      const apiBaseUrl = Deno.env.get('LLM_API_BASE_URL');
      const apiKey = Deno.env.get('LLM_API_KEY');
      const model = Deno.env.get('LLM_MODEL') || 'qwen-plus';

      if (!apiBaseUrl || !apiKey) {
        return new Response(
          JSON.stringify({ error: { code: 'LLM_NOT_CONFIGURED', message: 'LLM API未配置' } }),
          { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
        );
      }

      // Generate title if it's the first message
      if (generate_title) {
        try {
          const titlePrompt = `Summarize the following query into a concise title of no more than 8 words. Respond in the same language as the query. Respond with only the title text, no extra words or quotes. Query: "${question}"`;
          
          const titleLlmResponse = await fetch(`${apiBaseUrl}/chat/completions`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${apiKey}`,
            },
            body: JSON.stringify({
              model: model,
              messages: [{ role: 'user', content: titlePrompt }],
              temperature: 0.3,
              max_tokens: 20,
            }),
          });

          if (titleLlmResponse.ok) {
            const titleLlmData = await titleLlmResponse.json();
            const generatedTitle = titleLlmData.choices?.[0]?.message?.content.trim().replace(/"/g, '');

            if (generatedTitle) {
              await supabase
                .from('sessions')
                .update({ title: generatedTitle })
                .eq('id', session_id);
            }
          }
        } catch (titleError) {
          console.error('Failed to generate session title (non-critical):', titleError);
        }
      }

      const systemPrompt = conversation_type === 'qa' 
        ? `你是一位资深的科研助手，能够精准、深入地回答关于学术论文的问题。请基于提供的章节内容和你的知识库，用中文清晰、有条理地回答用户的问题。如果内容不足，可以结合外部知识。`
        : `你是一位富有创意的科研顾问，擅长激发新的研究思路。请基于用户提供的论文内容和研究方向，提出3个具体、新颖、可行的研究想法。每个想法应包含：1) 核心问题, 2) 创新点, 3) 简要方法。`;

      const userPrompt = conversation_type === 'qa'
        ? `${context ? `章节内容：\n${context}\n\n` : ''}用户问题：${question}\n\n请提供详细的解答。`
        : `${context ? `论文内容参考：\n${context}\n\n` : ''}用户需求：${question}\n\n请生成创新的研究想法。`;
      
      const llmResponse = await fetch(`${apiBaseUrl}/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${apiKey}`,
        },
        body: JSON.stringify({
          model: model,
          messages: [
            { role: 'system', content: systemPrompt },
            { role: 'user', content: userPrompt }
          ],
          temperature: conversation_type === 'qa' ? 0.7 : 0.8,
          max_tokens: 2000,
          stream: true, // Enable streaming
        }),
      });

      if (!llmResponse.ok) {
        const errorText = await llmResponse.text();
        throw new Error(`LLM API请求失败: ${llmResponse.status} - ${errorText}`);
      }

      if (!llmResponse.body) {
        throw new Error('No response body from LLM');
      }

      const [streamForClient, streamForDb] = llmResponse.body.tee();

      const saveToDb = async () => {
        try {
          const reader = streamForDb.getReader();
          const decoder = new TextDecoder();
          let fullText = "";

          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            const chunk = decoder.decode(value);
            const lines = chunk.split('\n').filter(line => line.trim() !== '');
            for (const line of lines) {
              if (line.startsWith('data: ')) {
                const data = line.substring(6);
                if (data !== '[DONE]') {
                  try {
                    const json = JSON.parse(data);
                    const content = json.choices[0]?.delta?.content;
                    if (content) {
                      fullText += content;
                    }
                  } catch (e) { /* Ignore parsing errors */ }
                }
              }
            }
          }

          await supabase.from('conversations').insert({
            paper_id, node_id, user_id: userId, role: 'user', content: question, conversation_type, session_id
          });
          await supabase.from('conversations').insert({
            paper_id, node_id, user_id: userId, role: 'assistant', content: fullText, conversation_type, session_id
          });
          await supabase.from('sessions').update({ updated_at: new Date().toISOString() }).eq('id', session_id);
        } catch (dbError) {
          console.error('Error saving conversation to DB:', dbError);
        }
      };

      saveToDb();

      const transformStream = new TransformStream({
        transform(chunk, controller) {
          const decoder = new TextDecoder();
          const text = decoder.decode(chunk);
          const lines = text.split('\n').filter(line => line.trim() !== '');
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const data = line.substring(6);
              if (data !== '[DONE]') {
                try {
                  const json = JSON.parse(data);
                  const content = json.choices[0]?.delta?.content;
                  if (content) {
                    controller.enqueue(new TextEncoder().encode(content));
                  }
                } catch (e) { /* Ignore parsing errors */ }
              }
            }
          }
        },
      });

      return new Response(streamForClient.pipeThrough(transformStream), {
        headers: { ...corsHeaders, 'Content-Type': 'text/plain; charset=utf-8' },
      });
    }

    return new Response(
      JSON.stringify({ error: { code: 'METHOD_NOT_ALLOWED', message: '不支持的HTTP方法' } }),
      { status: 405, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );

  } catch (error) {
    console.error('处理请求时发生错误:', error);
    return new Response(
      JSON.stringify({ error: { code: 'INTERNAL_ERROR', message: error.message } }),
      { status: 500, headers: { ...corsHeaders, 'Content-Type': 'application/json' } }
    );
  }
});