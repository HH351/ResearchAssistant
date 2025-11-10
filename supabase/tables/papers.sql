CREATE TABLE papers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    authors JSONB,
    abstract TEXT,
    publication_year INTEGER,
    venue VARCHAR(255),
    citation_count INTEGER DEFAULT 0,
    pdf_url TEXT,
    pdf_storage_url TEXT,
    semantic_scholar_id VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);