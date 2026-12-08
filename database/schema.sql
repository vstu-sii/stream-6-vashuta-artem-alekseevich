PRAGMA foreign_keys = ON;
BEGIN;
CREATE TABLE IF NOT EXISTS project (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS message (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES project(id),
    body TEXT NOT NULL,
    UNIQUE (project_id, id)
);
CREATE TABLE IF NOT EXISTS edit (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES project(id),
    UNIQUE (project_id, id)
);
CREATE TABLE IF NOT EXISTS revision (
    project_id INTEGER NOT NULL,
    edit_id INTEGER NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    message_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'cancelled')),
    description TEXT NOT NULL,
    PRIMARY KEY (edit_id, version),
    FOREIGN KEY (project_id, edit_id) REFERENCES edit(project_id, id),
    FOREIGN KEY (project_id, message_id) REFERENCES message(project_id, id)
);
COMMIT;
