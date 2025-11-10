Deno.serve(async (req) => {
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  };

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    const mineruToken = Deno.env.get('MinerU_API_Token');
    console.log('MinerU Token exists:', !!mineruToken);
    console.log('Token first 20 chars:', mineruToken?.substring(0, 20));

    const response = await fetch('https://mineru.net/api/v4/extract/task', {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${mineruToken}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        url: 'https://arxiv.org/pdf/1706.03762.pdf',
        enable_formula: true,
      }),
    });

    console.log('MinerU API Status:', response.status);
    const responseText = await response.text();
    console.log('MinerU API Response:', responseText);

    return new Response(
      JSON.stringify({
        status: response.status,
        ok: response.ok,
        responseBody: responseText,
        headers: Object.fromEntries(response.headers.entries())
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
