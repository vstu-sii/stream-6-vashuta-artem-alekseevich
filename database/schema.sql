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
CREATE TABLE IF NOT EXISTS project_member (
    project_id INTEGER NOT NULL REFERENCES project(id),
    user_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('designer', 'client')),
    PRIMARY KEY (project_id, user_id)
);
CREATE TABLE IF NOT EXISTS proposal (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL,
    edit_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    base_version INTEGER NOT NULL CHECK (base_version >= 0),
    status TEXT NOT NULL CHECK (status IN ('active', 'cancelled')),
    description TEXT NOT NULL,
    FOREIGN KEY (project_id, edit_id) REFERENCES edit(project_id, id),
    FOREIGN KEY (project_id, message_id) REFERENCES message(project_id, id)
);
CREATE TABLE IF NOT EXISTS approval (
    proposal_id INTEGER PRIMARY KEY REFERENCES proposal(id),
    designer_id TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS approve_proposal BEFORE INSERT ON approval
BEGIN
    SELECT CASE WHEN NOT EXISTS (
        SELECT 1 FROM proposal p JOIN project_member m ON m.project_id = p.project_id
        WHERE p.id = NEW.proposal_id AND m.user_id = NEW.designer_id AND m.role = 'designer'
    ) THEN RAISE(ABORT, 'designer permission required') END;
    SELECT CASE WHEN EXISTS (
        SELECT 1 FROM proposal p WHERE p.id = NEW.proposal_id AND p.base_version <>
            (SELECT COALESCE(MAX(version), 0) FROM revision WHERE edit_id = p.edit_id)
    ) THEN RAISE(ABORT, 'stale proposal') END;
    INSERT INTO revision (project_id, edit_id, version, message_id, status, description)
        SELECT project_id, edit_id, base_version + 1, message_id, status, description
        FROM proposal WHERE id = NEW.proposal_id;
END;
COMMIT;
