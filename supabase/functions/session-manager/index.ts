/// <reference types="../../types/deno.d.ts" />

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.45.0';

// Define request body shapes for type safety
interface ListSessionsRequest {
  action: 'list';
  paper_id: string;
  conversation_type: 'qa' | 'idea_generation';
  node_id?: string;
}

interface CreateSessionRequest {
  action?: 'create'; // Action is optional for creation
  paper_id: string;
  node_id?: string;
  conversation_type: 'qa' | 'idea_generation';
  title?: string;
}

interface UpdateSessionRequest {
  session_id: string;
  title: string;
}

interface DeleteSessionRequest {
  session_id: string;
}

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, GET, OPTIONS, PUT, DELETE, PATCH',
  'Access-Control-Max-Age': '86400',
};

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') {
    return new Response(null, { status: 200, headers: corsHeaders });
  }

  try {
    const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
    const supabaseKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
    const supabase = createClient(supabaseUrl, supabaseKey);

    const authHeader = req.headers.get('Authorization');
    if (!authHeader) {
      throw new Error('Missing authorization header');
    }

    const token = authHeader.replace('Bearer ', '');
    const { data: { user }, error: authError } = await supabase.auth.getUser(token);

    if (authError || !user) {
      throw new Error('Invalid user token');
    }

    // --- GET Request: List sessions (remains for RESTful compatibility) ---
    if (req.method === 'GET') {
      const url = new URL(req.url);
      const paperId = url.searchParams.get('paper_id');
      if (!paperId) throw new Error('paper_id is required for GET requests');

      let query = supabase
        .from('sessions')
        .select('*')
        .eq('paper_id', paperId)
        .eq('user_id', user.id)
        .order('updated_at', { ascending: false });
      
      const { data: sessions, error: fetchError } = await query;
      if (fetchError) throw fetchError;

      return new Response(JSON.stringify({ data: sessions }), {
        status: 200,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      });
    }

    // --- POST Request: Handles both LISTING and CREATING sessions ---
    if (req.method === 'POST') {
      const body: ListSessionsRequest | CreateSessionRequest = await req.json();

      // LIST SESSIONS
      if (body.action === 'list') {
        let query = supabase
          .from('sessions')
          .select('*')
          .eq('paper_id', body.paper_id)
          .eq('user_id', user.id)
          .eq('conversation_type', body.conversation_type)
          .order('updated_at', { ascending: false });

        const { data: sessions, error: fetchError } = await query;
        if (fetchError) throw fetchError;

        return new Response(JSON.stringify({ data: sessions }), {
          status: 200,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        });
      }

      // CREATE SESSION
      const defaultTitle = body.conversation_type === 'idea_generation'
        ? `New Idea Session ${new Date().toLocaleDateString('zh-CN')}`
        : `New Q&A Session ${new Date().toLocaleDateString('zh-CN')}`;

      const { data: newSession, error: createError } = await supabase
        .from('sessions')
        .insert({
          paper_id: body.paper_id,
          user_id: user.id,
          node_id: body.node_id || null,
          conversation_type: body.conversation_type,
          title: body.title || defaultTitle,
        })
        .select()
        .single();

      if (createError) throw createError;

      return new Response(JSON.stringify({ data: newSession }), {
        status: 201,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      });
    }

    // --- PATCH Request: Update a session (for renaming) ---
    if (req.method === 'PATCH') {
      const { session_id, title }: UpdateSessionRequest = await req.json();
      if (!session_id || !title) {
        throw new Error('session_id and title are required for PATCH requests');
      }

      const { data: updatedSession, error: updateError } = await supabase
        .from('sessions')
        .update({ title, updated_at: new Date().toISOString() })
        .eq('id', session_id)
        .eq('user_id', user.id)
        .select()
        .single();

      if (updateError) throw updateError;

      return new Response(JSON.stringify({ data: updatedSession }), {
        status: 200,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      });
    }

    // --- DELETE Request: Delete a session ---
    if (req.method === 'DELETE') {
      const body: DeleteSessionRequest = await req.json();
      if (!body.session_id) throw new Error('session_id is required');

      const { error: deleteError } = await supabase
        .from('sessions')
        .delete()
        .eq('id', body.session_id)
        .eq('user_id', user.id);

      if (deleteError) throw deleteError;

      return new Response(JSON.stringify({ message: 'Session deleted successfully' }), {
        status: 200,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      });
    }

    return new Response(JSON.stringify({ error: 'Method not allowed' }), {
      status: 405,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });

  } catch (error) {
    console.error('Error in session-manager:', error);
    return new Response(JSON.stringify({ error: { message: error.message } }), {
      status: 500,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });
  }
});