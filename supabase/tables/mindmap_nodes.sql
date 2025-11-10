CREATE TABLE mindmap_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    paper_id UUID NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    level INTEGER NOT NULL,
    title VARCHAR(500) NOT NULL,
    content TEXT,
    parent_id UUID REFERENCES mindmap_nodes(id) ON DELETE CASCADE,
    position_x FLOAT,
    position_y FLOAT,
    bounding_box JSONB,
    page_number INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);