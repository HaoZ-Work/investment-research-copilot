CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS vector;

-- Prompt templates
CREATE TABLE IF NOT EXISTS prompt_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    task_type TEXT NOT NULL,
    prompt_kind TEXT NOT NULL DEFAULT 'role_prompt',
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE prompt_templates
ADD COLUMN IF NOT EXISTS prompt_kind TEXT NOT NULL DEFAULT 'role_prompt';

-- Prompt versions
CREATE TABLE IF NOT EXISTS prompt_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id UUID NOT NULL REFERENCES prompt_templates(id) ON DELETE CASCADE,
    version INT NOT NULL,
    content TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (template_id, version)
);

-- Tasks
CREATE TABLE IF NOT EXISTS tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    role_profile TEXT NOT NULL DEFAULT 'financial_researcher',
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | running | completed | failed
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE tasks
ADD COLUMN IF NOT EXISTS role_profile TEXT NOT NULL DEFAULT 'financial_researcher';

-- Agent runs
CREATE TABLE IF NOT EXISTS agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | running | awaiting_approval | completed | failed
    prompt_version_id UUID REFERENCES prompt_versions(id),
    rendered_prompt TEXT,
    final_summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- Tool calls
CREATE TABLE IF NOT EXISTS tool_calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    input JSONB NOT NULL DEFAULT '{}',
    output JSONB,
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | running | completed | failed | blocked
    requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ
);

-- Approval requests
CREATE TABLE IF NOT EXISTS approval_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID NOT NULL REFERENCES agent_runs(id) ON DELETE CASCADE,
    tool_call_id UUID REFERENCES tool_calls(id),
    action_type TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending',  -- pending | approved | rejected
    decided_by TEXT,
    decided_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Demo financial data
CREATE TABLE IF NOT EXISTS demo_prices (
    date DATE NOT NULL,
    ticker TEXT NOT NULL,
    close FLOAT NOT NULL,
    returns FLOAT NOT NULL,
    pnl FLOAT NOT NULL,
    PRIMARY KEY (date, ticker)
);

-- Dataset catalog metadata
CREATE TABLE IF NOT EXISTS dataset_catalog (
    table_name TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    description TEXT NOT NULL,
    owner_role TEXT NOT NULL DEFAULT 'financial_data_engineer',
    business_domain TEXT NOT NULL DEFAULT 'market_data',
    field_descriptions JSONB NOT NULL DEFAULT '{}'::jsonb,
    default_time_column TEXT NOT NULL DEFAULT 'date',
    default_entity_column TEXT NOT NULL DEFAULT 'ticker',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Knowledge docs and chunks
CREATE TABLE IF NOT EXISTS knowledge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL UNIQUE,
    content_md TEXT NOT NULL,
    role_profile TEXT NOT NULL DEFAULT 'financial_researcher',
    knowledge_scope TEXT NOT NULL DEFAULT 'research_methodology',
    tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    indexed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    role_profile TEXT NOT NULL DEFAULT 'financial_researcher',
    knowledge_scope TEXT NOT NULL DEFAULT 'research_methodology',
    chunk_index INT NOT NULL,
    chunk_text TEXT NOT NULL,
    token_text TEXT NOT NULL,
    embedding VECTOR(1536),
    embedding_provider TEXT NOT NULL DEFAULT 'local_hashing',
    embedding_model TEXT NOT NULL DEFAULT 'hashing-1536',
    embedding_dim INT NOT NULL DEFAULT 1536,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE knowledge_chunks
DROP COLUMN IF EXISTS embedding;

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS embedding VECTOR(1536);

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS embedding_provider TEXT NOT NULL DEFAULT 'local_hashing';

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT 'hashing-1536';

ALTER TABLE knowledge_chunks
ADD COLUMN IF NOT EXISTS embedding_dim INT NOT NULL DEFAULT 1536;

-- Indexes
CREATE INDEX IF NOT EXISTS idx_agent_runs_task_id ON agent_runs(task_id);
CREATE INDEX IF NOT EXISTS idx_tasks_role_profile ON tasks(role_profile);
CREATE INDEX IF NOT EXISTS idx_prompt_templates_kind_role ON prompt_templates(prompt_kind, task_type);
CREATE INDEX IF NOT EXISTS idx_tool_calls_run_id ON tool_calls(run_id);
CREATE INDEX IF NOT EXISTS idx_approval_requests_run_id ON approval_requests(run_id);
CREATE INDEX IF NOT EXISTS idx_approval_requests_status ON approval_requests(status);
CREATE INDEX IF NOT EXISTS idx_demo_prices_ticker ON demo_prices(ticker);
CREATE INDEX IF NOT EXISTS idx_dataset_catalog_owner_domain
ON dataset_catalog(owner_role, business_domain);
CREATE INDEX IF NOT EXISTS idx_knowledge_docs_role_scope ON knowledge_documents(role_profile, knowledge_scope, status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_knowledge_documents_title ON knowledge_documents(title);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_doc_id ON knowledge_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_role_scope ON knowledge_chunks(role_profile, knowledge_scope);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding_meta ON knowledge_chunks(embedding_provider, embedding_model);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding_hnsw
ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);

-- Prompt Eval benchmark tables
CREATE TABLE IF NOT EXISTS benchmark_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    input_text TEXT NOT NULL,
    role_profile TEXT NOT NULL DEFAULT 'financial_researcher',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    version_a_id UUID NOT NULL REFERENCES prompt_versions(id),
    version_b_id UUID NOT NULL REFERENCES prompt_versions(id),
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS eval_run_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    eval_run_id UUID NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
    benchmark_task_id UUID NOT NULL REFERENCES benchmark_tasks(id),
    prompt_version_id UUID NOT NULL REFERENCES prompt_versions(id),
    run_id UUID REFERENCES agent_runs(id),
    tool_call_count INT,
    tool_success_rate FLOAT,
    final_summary_length INT,
    task_completed BOOLEAN,
    duration_seconds FLOAT,
    status TEXT NOT NULL DEFAULT 'pending',
    error TEXT
);

CREATE INDEX IF NOT EXISTS idx_eval_run_items_eval_run_id ON eval_run_items(eval_run_id);

-- Task Template Eval support
ALTER TABLE eval_runs ADD COLUMN IF NOT EXISTS eval_type TEXT NOT NULL DEFAULT 'role_prompt';
ALTER TABLE eval_run_items ALTER COLUMN benchmark_task_id DROP NOT NULL;
