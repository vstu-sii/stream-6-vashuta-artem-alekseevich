-- Bind :project_id and :number. Each edit contributes its last accepted
-- state up to that checklist version. Apply cancellation after ranking.
WITH ranked AS (
    SELECT r.*, ROW_NUMBER() OVER (
        PARTITION BY r.edit_id ORDER BY c.number DESC
    ) AS position
    FROM checklist_change c
    JOIN revision r ON r.edit_id = c.edit_id AND r.version = c.revision_version
    WHERE c.project_id = :project_id AND c.number <= :number
      AND EXISTS (SELECT 1 FROM checklist_version v
                  WHERE v.project_id = :project_id AND v.number = :number)
)
SELECT edit_id, description, message_id FROM ranked
WHERE position = 1 AND status = 'active' ORDER BY edit_id;
