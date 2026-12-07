CREATE TABLE IF NOT EXISTS storage_users (
 user_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(user_id)) > 0),
 display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
 registered_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS storage_resources (
 resource_id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(resource_id)) > 0),
 display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
 kind TEXT NOT NULL CHECK (length(trim(kind)) > 0),
 provider TEXT,
 locator TEXT,
 binding_source TEXT NOT NULL CHECK (length(trim(binding_source)) > 0),
 registered_at INTEGER NOT NULL,
 CHECK ((provider IS NULL AND locator IS NULL)
     OR (provider IS NOT NULL AND length(trim(provider)) > 0
         AND locator IS NOT NULL AND length(trim(locator)) > 0)),
 UNIQUE (provider, kind, locator)
);

CREATE TABLE IF NOT EXISTS storage_user_resource_index (
 user_id TEXT NOT NULL REFERENCES storage_users(user_id),
 resource_id TEXT NOT NULL REFERENCES storage_resources(resource_id),
 relation TEXT NOT NULL CHECK (relation IN ('owner', 'shared')),
 mode TEXT NOT NULL CHECK (mode IN ('current', 'legacy-read', 'planned')),
 recorded_at INTEGER NOT NULL,
 PRIMARY KEY (user_id, resource_id)
) WITHOUT ROWID;

CREATE UNIQUE INDEX IF NOT EXISTS storage_user_resource_one_owner
 ON storage_user_resource_index(resource_id) WHERE relation = 'owner';

CREATE INDEX IF NOT EXISTS storage_user_resource_by_resource
 ON storage_user_resource_index(resource_id, user_id);

CREATE TRIGGER IF NOT EXISTS storage_resources_keep_bound_identity
 BEFORE UPDATE OF provider, kind, locator ON storage_resources
 WHEN OLD.provider IS NOT NULL AND
      (NEW.provider IS NOT OLD.provider OR NEW.kind IS NOT OLD.kind OR NEW.locator IS NOT OLD.locator)
 BEGIN
  SELECT RAISE(ABORT, 'Register a new resource for a different provider location');
 END;
