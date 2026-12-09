MATCH (d:Decision)
WITH collect(DISTINCT d.decision_id) AS decision_ids
OPTIONAL MATCH (doc:Document)
RETURN decision_ids, collect(DISTINCT doc.doc_id) AS document_ids
