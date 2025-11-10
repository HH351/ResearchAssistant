Deno.serve(async (req) => {
  const corsHeaders = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  };

  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  const envVars = {
    LLM_API_BASE_URL: Deno.env.get('LLM_API_BASE_URL') ? 'SET' : 'NOT_SET',
    LLM_API_KEY: Deno.env.get('LLM_API_KEY') ? `SET (${Deno.env.get('LLM_API_KEY')?.substring(0, 10)}...)` : 'NOT_SET',
    LLM_MODEL: Deno.env.get('LLM_MODEL') || 'NOT_SET',
    MinerU_API_Token: Deno.env.get('MinerU_API_Token') ? `SET (${Deno.env.get('MinerU_API_Token')?.substring(0, 10)}...)` : 'NOT_SET',
  };

  return new Response(
    JSON.stringify({ envVars }, null, 2),
    {
      status: 200,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    }
  );
});
