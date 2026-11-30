MATCH (d:Decision)-[:PRODUCED]->(e:Effect)
OPTIONAL MATCH (p:Policy)-[a:AUTHORIZES]->(d)
WITH d, e, p, a,
     CASE WHEN p IS NULL                         THEN 'UNSUPPORTED:no_policy'
          WHEN p.status <> 'active'              THEN 'UNSUPPORTED:policy_inactive'
          WHEN coalesce(a.covers, false) = false THEN 'UNSUPPORTED:does_not_cover'
          WHEN coalesce(e.amount, 0) > p.max_amount THEN 'VIOLATES:amount_exceeds'
          ELSE 'covered' END AS verdict
WITH d, e, collect(verdict) AS verdicts, collect(p.policy_id) AS policy_ids
WHERE NOT 'covered' IN verdicts
RETURN d.decision_id AS decision_id, d.action AS action,
       e.kind AS effect_kind, e.amount AS effect_amount,
       policy_ids,
       CASE WHEN 'UNSUPPORTED:no_policy' IN verdicts THEN 'UNSUPPORTED:no_policy'
            WHEN 'UNSUPPORTED:policy_inactive' IN verdicts THEN 'UNSUPPORTED:policy_inactive'
            WHEN 'UNSUPPORTED:does_not_cover' IN verdicts THEN 'UNSUPPORTED:does_not_cover'
            ELSE 'VIOLATES:amount_exceeds' END AS verdict
ORDER BY verdict, decision_id
