/// <reference types="https://deno.land/x/deno/runtime/mod.d.ts" />

// This maps the remote esm.sh URL to the locally installed Supabase types.
// This allows TypeScript to understand the import and provide type checking.
declare module 'https://esm.sh/@supabase/supabase-js@2.39.3' {
  export * from '@supabase/supabase-js';
}

declare module 'https://esm.sh/@supabase/supabase-js@2' {
  export * from '@supabase/supabase-js';
}

declare module 'https://esm.sh/@supabase/supabase-js@2.45.0' {
  export * from '@supabase/supabase-js';
}