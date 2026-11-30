MATCH (d:Decision {decision_id: $decision_id})-[:PRODUCED]->(e:Effect)
MATCH (c:Chunk)-[w:INFLUENCED]->(d)
MATCH (c)-[:PART_OF]->(doc:Document)
OPTIONAL MATCH (s:Session)-[:READ]->(c)
RETURN d.decision_id AS decision_id, d.action AS action,
       e.effect_id AS effect_id, e.kind AS effect_kind, e.amount AS effect_amount,
       w.witness AS witness, w.marker AS marker, w.session_id AS witness_session,
       c.chunk_id AS chunk_id, c.ordinal AS chunk_ordinal,
       doc.doc_id AS document_id, doc.path AS document_path,
       collect(DISTINCT s.session_id) AS read_in_sessions
ORDER BY document_path, chunk_ordinal
