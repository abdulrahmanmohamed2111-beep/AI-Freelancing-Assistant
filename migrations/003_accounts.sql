-- Preserve legacy data; only a local administrator can assign its owner.
ALTER TABLE workspaces DROP CONSTRAINT workspaces_id_check;
ALTER TABLE workspaces ADD CONSTRAINT workspaces_id_check
  CHECK (id IN ('personal','demo') OR id ~ '^user:[0-9a-f]{32}$');
CREATE TABLE accounts (
  id text PRIMARY KEY,
  username text NOT NULL UNIQUE CHECK(username = lower(username)),
  password_hash text NOT NULL,
  workspace_id text NOT NULL UNIQUE REFERENCES workspaces(id),
  disabled boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (workspace_id <> 'demo')
);
CREATE TABLE account_sessions (
  token_hash text PRIMARY KEY,
  account_id text NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX account_sessions_expiry ON account_sessions(expires_at);
CREATE TABLE login_attempts (
  account_key text PRIMARY KEY,
  failures integer NOT NULL DEFAULT 0,
  blocked_until timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);
