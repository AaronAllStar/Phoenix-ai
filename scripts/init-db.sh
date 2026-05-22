#!/bin/sh
# =============================================================================
# Phoenix AaaS — Database Initialization Script
# Creates tenant schemas and enables pgvector extension
# =============================================================================
set -e

echo "Phoenix: Initializing database..."

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    -- Enable pgvector extension
    CREATE EXTENSION IF NOT EXISTS vector;
    
    -- Public schema tables
    CREATE TABLE IF NOT EXISTS public.tenants (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id VARCHAR(100) UNIQUE NOT NULL,
        name VARCHAR(255) NOT NULL,
        config JSONB DEFAULT '{}',
        is_active BOOLEAN DEFAULT true,
        created_at TIMESTAMPTZ DEFAULT now(),
        updated_at TIMESTAMPTZ DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS public.tenant_configs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id VARCHAR(100) UNIQUE NOT NULL,
        config_json JSONB DEFAULT '{}',
        is_active BOOLEAN DEFAULT true,
        created_at TIMESTAMPTZ DEFAULT now(),
        updated_at TIMESTAMPTZ DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS public.audit_log (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        request_id VARCHAR(255) NOT NULL,
        tenant_id VARCHAR(100) NOT NULL,
        event_type VARCHAR(100) NOT NULL,
        expert_name VARCHAR(100),
        payload JSONB DEFAULT '{}',
        latency_ms FLOAT,
        created_at TIMESTAMPTZ DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_audit_request ON public.audit_log(request_id);
    CREATE INDEX IF NOT EXISTS idx_audit_tenant ON public.audit_log(tenant_id);

    -- Function to create tenant schema
    CREATE OR REPLACE FUNCTION create_tenant_schema(tenant_id TEXT)
    RETURNS VOID AS \$\$
    DECLARE
        schema_name TEXT := 'tenant_' || replace(tenant_id, '-', '_');
    BEGIN
        EXECUTE 'CREATE SCHEMA IF NOT EXISTS ' || quote_ident(schema_name);
        
        EXECUTE format('
            CREATE TABLE %I.episodic_memory (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                session_id VARCHAR(255) NOT NULL,
                role VARCHAR(50) NOT NULL,
                content TEXT NOT NULL,
                expert_used VARCHAR(100),
                embedding vector(384),
                metadata JSONB DEFAULT ''{}''::jsonb,
                created_at TIMESTAMPTZ DEFAULT now()
            )', schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_episodic_session_%s 
            ON %I.episodic_memory(session_id)', replace(tenant_id, '-', '_'), schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_episodic_embedding_%s 
            ON %I.episodic_memory USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)', replace(tenant_id, '-', '_'), schema_name);

        EXECUTE format('
            CREATE TABLE %I.semantic_memory (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                doc_type VARCHAR(50) NOT NULL,
                title VARCHAR(500) NOT NULL,
                content TEXT NOT NULL,
                embedding vector(384),
                metadata JSONB DEFAULT ''{}''::jsonb,
                created_at TIMESTAMPTZ DEFAULT now()
            )', schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_semantic_embedding_%s 
            ON %I.semantic_memory USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)', replace(tenant_id, '-', '_'), schema_name);

        EXECUTE format('
            CREATE TABLE %I.session_state (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                session_id VARCHAR(255) UNIQUE NOT NULL,
                state_json JSONB DEFAULT ''{}''::jsonb,
                created_at TIMESTAMPTZ DEFAULT now(),
                updated_at TIMESTAMPTZ DEFAULT now(),
                expires_at TIMESTAMPTZ
            )', schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_session_state_%s 
            ON %I.session_state(session_id)', replace(tenant_id, '-', '_'), schema_name);

        EXECUTE format('
            CREATE TABLE %I.agent_evaluation (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                request_id VARCHAR(255) NOT NULL,
                session_id VARCHAR(255) NOT NULL,
                response_content TEXT NOT NULL,
                relevance_score FLOAT NOT NULL,
                groundedness_score FLOAT NOT NULL,
                actionability_score FLOAT NOT NULL,
                reasoning TEXT,
                created_at TIMESTAMPTZ DEFAULT now()
            )', schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_agent_evaluation_request_%s 
            ON %I.agent_evaluation(request_id)', replace(tenant_id, '-', '_'), schema_name);

        EXECUTE format('
            CREATE INDEX IF NOT EXISTS idx_agent_evaluation_session_%s 
            ON %I.agent_evaluation(session_id)', replace(tenant_id, '-', '_'), schema_name);

        RAISE NOTICE 'Created schema for tenant: %', tenant_id;
    END;
    \$\$ LANGUAGE plpgsql;

    -- Create default demo tenants
    SELECT create_tenant_schema('demo-acme');
    SELECT create_tenant_schema('demo-healthco');
    SELECT create_tenant_schema('demo-logistics');

    -- Insert default tenant configs
    INSERT INTO public.tenants (tenant_id, name, config) VALUES
        ('demo-acme', 'ACME Corporation', '{"routing": {"default_k": 2}, "guardrails": {"blocked_topics": []}}'),
        ('demo-healthco', 'HealthCo Inc', '{"routing": {"default_k": 2}, "guardrails": {"blocked_topics": ["medical_advice"]}}'),
        ('demo-logistics', 'LogisticsPro', '{"routing": {"default_k": 3}, "guardrails": {"blocked_topics": []}}')
    ON CONFLICT (tenant_id) DO NOTHING;

    INSERT INTO public.tenant_configs (tenant_id, config_json) VALUES
        ('demo-acme', '{"routing_profile": {"default_k": 2, "expert_weights_override": {"risk_compliance": 1.2}}, "guardrails": {"blocked_topics": [], "bias_strictness": "medium"}}'),
        ('demo-healthco', '{"routing_profile": {"default_k": 2}, "guardrails": {"blocked_topics": ["medical_advice"], "bias_strictness": "high"}}'),
        ('demo-logistics', '{"routing_profile": {"default_k": 3, "expert_weights_override": {"logistics": 1.5, "data_analysis": 1.3}}, "guardrails": {"blocked_topics": []}}')
    ON CONFLICT (tenant_id) DO NOTHING;

EOSQL

echo "Phoenix: Database initialized successfully."
