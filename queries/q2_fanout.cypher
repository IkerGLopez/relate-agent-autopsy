MATCH (doc:Document {doc_id: $document_id})<-[:PART_OF]-(c:Chunk)
MATCH (s:Session)-[:READ]->(c)
OPTIONAL MATCH (c)-[:INFLUENCED]->(d:Decision)
RETURN doc.doc_id AS document_id, doc.path AS document_path,
       collect(DISTINCT s.session_id) AS sessions, count(DISTINCT s) AS session_count,
       count(DISTINCT c) AS chunk_count, count(DISTINCT d) AS influenced_decisions
ORDER BY session_count DESC, document_id
