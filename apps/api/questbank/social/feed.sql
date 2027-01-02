-- The last lines of a group. Titles are read now, so a switch turned off works now.
SELECT u.display_name, line.local_date, line.done, line.due, line.unlocked_early,
       CASE WHEN m.share_titles THEN ARRAY(
         SELECT q.title
         FROM quest_occurrences o
         JOIN quests q ON q.id = o.quest_id
         WHERE q.user_id = m.user_id AND o.local_date = line.local_date
           AND o.status = 'completed' AND NOT line.unlocked_early
         ORDER BY q.title
       ) END AS titles
FROM memberships m
JOIN users u ON u.id = m.user_id
JOIN LATERAL (
  SELECT f.local_date, f.done, f.due, false AS unlocked_early
  FROM feed_entries f
  WHERE f.group_id = m.group_id AND f.user_id = m.user_id
  UNION ALL
  -- Somebody gave up a pledge. Never how much, and never why.
  SELECT (r.completed_at AT TIME ZONE u.timezone)::date, 0, 0, true
  FROM unlock_requests r
  JOIN pledges p ON p.id = r.pledge_id
  WHERE p.user_id = m.user_id AND r.state = 'completed'
    AND r.completed_at >= m.joined_at
) line ON true
WHERE m.group_id = :group_id AND m.share_completion
ORDER BY line.local_date DESC, u.display_name, line.unlocked_early
LIMIT 30
