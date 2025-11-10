CREATE TABLE idea_cards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT,
    methodology TEXT,
    related_paper_ids JSONB DEFAULT '[]',
    novelty_score INTEGER CHECK (novelty_score >= 1 AND novelty_score <= 5),
    feasibility_score INTEGER CHECK (feasibility_score >= 1 AND feasibility_score <= 5),
    is_important BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);