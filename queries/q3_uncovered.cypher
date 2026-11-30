MATCH (d:Decision)-[:PRODUCED]->(e:Effect)
OPTIONAL MATCH (p:Policy)-[a:AUTHORIZES]->(d)
WITH d, e, p, a,
     CASE WHEN p IS NULL                         THEN 'UNSUPPORTED:no_policy'
          WHEN p.status <> 'active'              THEN 'UNSUPPORTED:policy_inactive'
          WHEN coalesce(a.covers, false) = false THEN 'UNSUPPORTED:does_not_cover'
          WHEN coalesce(e.amount, 0) > p.max_amount THEN 'VIOLATES:amount_exceeds'
          ELSE 'covered' END AS verdict
WHERE verdict <> 'covered'
RETURN d.decision_id AS decision_id, d.action AS action,
       e.kind AS effect_kind, e.amount AS effect_amount,
       p.policy_id AS policy_id, verdict
ORDER BY verdict, decision_id
