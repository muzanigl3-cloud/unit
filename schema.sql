CREATE TABLE IF NOT EXISTS match_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tournament_name TEXT NOT NULL,
    group_round_name TEXT NOT NULL,
    round_name TEXT NOT NULL,
    qualifying_teams INTEGER NOT NULL,
    standings JSONB NOT NULL,
    created_by BIGINT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_match_results_created_at ON match_results (created_at DESC);
