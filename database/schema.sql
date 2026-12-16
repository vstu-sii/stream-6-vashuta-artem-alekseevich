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
    status TEXT NOT NULL CHECK (status IN ('active', 'cancelled', 'needs_clarification')),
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
    status TEXT NOT NULL CHECK (status IN ('active', 'changed', 'cancelled', 'needs_clarification')),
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
        SELECT project_id, edit_id, base_version + 1, message_id,
               CASE status WHEN 'changed' THEN 'active' ELSE status END, description
        FROM proposal WHERE id = NEW.proposal_id;
END;

CREATE TABLE IF NOT EXISTS checklist_version (
    project_id INTEGER NOT NULL REFERENCES project(id),
    number INTEGER NOT NULL CHECK (number >= 0),
    approved_by TEXT,
    approved_at TEXT,
    PRIMARY KEY (project_id, number)
);
CREATE TABLE IF NOT EXISTS checklist_change (
    project_id INTEGER NOT NULL,
    number INTEGER NOT NULL,
    proposal_id INTEGER UNIQUE REFERENCES approval(proposal_id) DEFERRABLE INITIALLY DEFERRED,
    edit_id INTEGER NOT NULL,
    revision_version INTEGER NOT NULL,
    PRIMARY KEY (project_id, number, edit_id),
    CHECK (number = 0 OR proposal_id IS NOT NULL),
    FOREIGN KEY (project_id, number) REFERENCES checklist_version(project_id, number),
    FOREIGN KEY (project_id, edit_id) REFERENCES edit(project_id, id),
    FOREIGN KEY (edit_id, revision_version) REFERENCES revision(edit_id, version)
        DEFERRABLE INITIALLY DEFERRED
);
CREATE TRIGGER IF NOT EXISTS require_confirmation_metadata
BEFORE INSERT ON checklist_version WHEN NEW.number > 0
BEGIN
    SELECT CASE WHEN NEW.approved_at IS NULL OR NOT EXISTS (
        SELECT 1 FROM project_member WHERE project_id=NEW.project_id
          AND user_id=NEW.approved_by AND role='designer'
    ) THEN RAISE(ABORT, 'designer and confirmation time required') END;
END;
-- Existing v2 projects enter the new history at their last accepted state.
INSERT INTO checklist_version (project_id, number)
SELECT DISTINCT r.project_id, 0 FROM revision r
WHERE NOT EXISTS (SELECT 1 FROM checklist_version v WHERE v.project_id=r.project_id);
INSERT INTO checklist_change
SELECT r.project_id, 0, a.proposal_id, r.edit_id, r.version
FROM revision r
LEFT JOIN proposal p ON p.edit_id=r.edit_id AND p.base_version+1=r.version
    AND EXISTS (SELECT 1 FROM approval WHERE proposal_id=p.id)
LEFT JOIN approval a ON a.proposal_id=p.id
WHERE EXISTS (SELECT 1 FROM checklist_version v WHERE v.project_id=r.project_id AND number=0)
  AND NOT EXISTS (SELECT 1 FROM checklist_change c WHERE c.project_id=r.project_id)
  AND r.version=(SELECT MAX(version) FROM revision WHERE edit_id=r.edit_id);
CREATE TRIGGER IF NOT EXISTS require_checklist_batch BEFORE INSERT ON approval
BEGIN
    SELECT CASE WHEN NOT EXISTS (
        SELECT 1 FROM checklist_change c JOIN proposal p ON p.id=c.proposal_id
        WHERE p.id=NEW.proposal_id AND c.project_id=p.project_id AND c.edit_id=p.edit_id
          AND c.revision_version=p.base_version+1 AND c.number>0
    ) THEN RAISE(ABORT, 'checklist batch required') END;
END;
CREATE UNIQUE INDEX IF NOT EXISTS proposal_project_id ON proposal(project_id,id);
CREATE TABLE IF NOT EXISTS analysis (
    project_id INTEGER NOT NULL REFERENCES project(id),
    batch_id TEXT NOT NULL,
    sequence_no INTEGER NOT NULL CHECK (sequence_no >= 0),
    base_number INTEGER NOT NULL CHECK (base_number >= 0),
    request_hash TEXT NOT NULL,
    draft TEXT NOT NULL CHECK (json_valid(draft)),
    PRIMARY KEY (project_id,batch_id),
    UNIQUE (project_id,sequence_no)
);
CREATE TABLE IF NOT EXISTS batch_message (
    project_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0),
    message_id INTEGER NOT NULL,
    author TEXT NOT NULL,
    PRIMARY KEY (project_id,batch_id,position),
    UNIQUE (project_id,message_id),
    FOREIGN KEY (project_id,batch_id) REFERENCES analysis(project_id,batch_id),
    FOREIGN KEY (project_id,message_id) REFERENCES message(project_id,id)
);
CREATE TABLE IF NOT EXISTS analysis_item (
    project_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    item_key TEXT NOT NULL,
    proposal_id INTEGER NOT NULL UNIQUE,
    event TEXT NOT NULL CHECK (event IN ('added','changed','cancelled')),
    PRIMARY KEY (project_id,batch_id,item_key),
    FOREIGN KEY (project_id,batch_id) REFERENCES analysis(project_id,batch_id),
    FOREIGN KEY (project_id,proposal_id) REFERENCES proposal(project_id,id)
);
CREATE TABLE IF NOT EXISTS proposal_source (
    project_id INTEGER NOT NULL,
    proposal_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    quote TEXT NOT NULL CHECK (length(trim(quote)) > 0),
    PRIMARY KEY (proposal_id,message_id,quote),
    FOREIGN KEY (project_id,proposal_id) REFERENCES proposal(project_id,id),
    FOREIGN KEY (project_id,message_id) REFERENCES message(project_id,id)
);
CREATE TRIGGER IF NOT EXISTS check_quote BEFORE INSERT ON proposal_source
WHEN NOT EXISTS (SELECT 1 FROM message WHERE project_id=NEW.project_id
    AND id=NEW.message_id AND instr(body,NEW.quote)>0)
BEGIN
    SELECT RAISE(ABORT, 'invalid quote');
END;
CREATE TRIGGER IF NOT EXISTS check_analysis BEFORE INSERT ON checklist_change
WHEN EXISTS (
    SELECT 1 FROM analysis_item i JOIN analysis a USING(project_id,batch_id)
    WHERE i.proposal_id=NEW.proposal_id AND
      (a.base_number<>NEW.number-1 OR NOT EXISTS (
        SELECT 1 FROM proposal_source s JOIN proposal p ON p.id=s.proposal_id
        WHERE s.proposal_id=i.proposal_id AND s.message_id=p.message_id
      ))
)
BEGIN
    SELECT RAISE(ABORT, 'stale analysis or missing source');
END;
COMMIT;
