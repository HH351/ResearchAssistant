Deno.serve(async (req) => {
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  };

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    const apiBaseUrl = Deno.env.get('LLM_API_BASE_URL');
    const apiKey = Deno.env.get('LLM_API_KEY');
    const model = Deno.env.get('LLM_MODEL');

    console.log('LLM API Config:');
    console.log('Base URL:', apiBaseUrl);
    console.log('API Key (first 20):', apiKey?.substring(0, 20));
    console.log('Model:', model);

    const response = await fetch(`${apiBaseUrl}/chat/completions`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: model,
        messages: [
          {
            role: 'system',
            content: '你是一个测试助手'
          },
          {
            role: 'user',
            content: '请回复"测试成功"'
          }
        ],
        temperature: 0.7
      }),
    });

    console.log('LLM API Status:', response.status);
    const responseText = await response.text();
    console.log('LLM API Response:', responseText);

    return new Response(
      JSON.stringify({
        status: response.status,
        ok: response.ok,
        responseBody: responseText,
        config: {
          baseUrl: apiBaseUrl,
          apiKeyPrefix: apiKey?.substring(0, 20),
          model: model
        }
      }, null, 2),
      {
        status: 200,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      }
    );
  } catch (error) {
    console.error('Error:', error);
    return new Response(
      JSON.stringify({ error: error.message }, null, 2),
      {
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      }
    );
  }
});
