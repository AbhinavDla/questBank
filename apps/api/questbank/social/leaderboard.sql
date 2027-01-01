-- Who did how much of their week. Each WITH step is a small table for the next one.
WITH facts AS (
  SELECT m.user_id, o.local_date AS day,
         CASE WHEN mk.status = 'done' OR o.status = 'completed' THEN 'done'
              WHEN mk.status = 'forgiven' THEN 'skipped'
              WHEN mk.status = 'pending' OR o.status = 'pending' THEN 'open'
              WHEN o.status = 'missed' THEN 'missed'
              ELSE 'skipped'  -- frozen and excused
         END AS state
  FROM memberships m
  JOIN quests q ON q.user_id = m.user_id
  JOIN quest_occurrences o ON o.quest_id = q.id
  LEFT JOIN makeups mk ON mk.missed_occurrence_id = o.id
  WHERE m.group_id = :group_id
    AND m.share_completion  -- privacy lives in the query, not on a screen
    AND o.local_date <= :sunday
),
week AS (
  SELECT user_id, count(*) FILTER (WHERE state = 'done') AS done, count(*) AS due
  FROM facts
  WHERE day >= :monday AND state IN ('done', 'missed')
  GROUP BY user_id
),
days AS (  -- one missed task breaks the whole day
  SELECT user_id, day,
         bool_or(state = 'missed') AS missed, bool_or(state = 'open') AS open
  FROM facts
  WHERE state <> 'skipped'
  GROUP BY user_id, day
),
last_miss AS (
  SELECT user_id, max(day) FILTER (WHERE missed) AS day FROM days GROUP BY user_id
),
streaks AS (  -- the good days since the last bad one
  SELECT d.user_id, count(*) AS streak
  FROM days d
  JOIN last_miss lm ON lm.user_id = d.user_id
  WHERE NOT d.missed AND NOT d.open AND (lm.day IS NULL OR d.day > lm.day)
  GROUP BY d.user_id
)
SELECT u.id AS user_id, u.display_name, w.done, w.due,
       100 * w.done / w.due AS percent,
       coalesce(s.streak, 0) AS streak,
       RANK() OVER (
         ORDER BY 1.0 * w.done / w.due DESC, coalesce(s.streak, 0) DESC
       ) AS place
FROM week w
JOIN users u ON u.id = w.user_id
LEFT JOIN streaks s ON s.user_id = w.user_id
ORDER BY place, u.display_name
