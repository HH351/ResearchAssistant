-- Migration: create_papers_storage_bucket
-- Created at: 1762147040


INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('papers', 'papers', true, 209715200, ARRAY['application/pdf']::text[])
ON CONFLICT (id) DO NOTHING;

-- 设置公开访问策略
CREATE POLICY IF NOT EXISTS "Public Access"
ON storage.objects FOR SELECT
USING (bucket_id = 'papers');

CREATE POLICY IF NOT EXISTS "Authenticated Upload"
ON storage.objects FOR INSERT
WITH CHECK (bucket_id = 'papers');

CREATE POLICY IF NOT EXISTS "Authenticated Update"
ON storage.objects FOR UPDATE
USING (bucket_id = 'papers');

CREATE POLICY IF NOT EXISTS "Authenticated Delete"
ON storage.objects FOR DELETE
USING (bucket_id = 'papers');
;