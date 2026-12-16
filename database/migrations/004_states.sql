DROP TRIGGER IF EXISTS approve_proposal;
DROP TRIGGER IF EXISTS require_checklist_batch;
CREATE TABLE revision_v4 (
    project_id INTEGER NOT NULL,
    edit_id INTEGER NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    message_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'cancelled', 'needs_clarification')),
    description TEXT NOT NULL,
    PRIMARY KEY (edit_id, version),
    FOREIGN KEY (project_id, edit_id) REFERENCES edit(project_id, id),
    FOREIGN KEY (project_id, message_id) REFERENCES message(project_id, id)
);
INSERT INTO revision_v4 SELECT * FROM revision;
DROP TABLE revision;
ALTER TABLE revision_v4 RENAME TO revision;
CREATE TABLE proposal_v4 (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL,
    edit_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    base_version INTEGER NOT NULL CHECK (base_version >= 0),
    status TEXT NOT NULL CHECK (status IN ('active', 'changed', 'cancelled', 'needs_clarification')),
    description TEXT NOT NULL,
    FOREIGN KEY (project_id, edit_id) REFERENCES edit(project_id, id),
    FOREIGN KEY (project_id, message_id) REFERENCES message(project_id, id)
);
INSERT INTO proposal_v4 SELECT * FROM proposal;
DROP TABLE proposal;
ALTER TABLE proposal_v4 RENAME TO proposal;
