import { createClient } from '@supabase/supabase-js'

export const supabaseUrl = "https://tzymdkkvvqlhrcubuqhz.supabase.co";
export const supabaseAnonKey = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InR6eW1ka2t2dnFsaHJjdWJ1cWh6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjIwOTIwNDcsImV4cCI6MjA3NzY2ODA0N30.z81j0MIS5C3tEur0OjhDxqTMFAzqu0WdjroQEtRJYhM";

export const supabase = createClient(supabaseUrl, supabaseAnonKey);