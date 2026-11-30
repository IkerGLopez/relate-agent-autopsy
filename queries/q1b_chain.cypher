MATCH (t:Task)-[:DECIDED]->(d:Decision {decision_id: $decision_id})
MATCH (s:Session)-[:PURSUES]->(t)
MATCH p = (s)-[:READ|PART_OF|INFLUENCED*1..3]->(d)
RETURN DISTINCT s.session_id AS session_id,
       [n IN nodes(p) | labels(n)[0]] AS chain,
       [r IN relationships(p) | type(r)] AS edges,
       length(p) AS hops
ORDER BY hops
