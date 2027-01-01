-- The last lines of a group. Titles are read now, so a switch turned off works now.
SELECT u.display_name, f.local_date, f.done, f.due,
       CASE WHEN m.share_titles THEN ARRAY(
         SELECT q.title
         FROM quest_occurrences o
         JOIN quests q ON q.id = o.quest_id
         WHERE q.user_id = f.user_id AND o.local_date = f.local_date
           AND o.status = 'completed'
         ORDER BY q.title
       ) END AS titles
FROM feed_entries f
JOIN memberships m ON m.group_id = f.group_id AND m.user_id = f.user_id
JOIN users u ON u.id = f.user_id
WHERE f.group_id = :group_id AND m.share_completion
ORDER BY f.local_date DESC, u.display_name
LIMIT 30
