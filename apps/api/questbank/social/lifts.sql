-- The best set of each member for a few well-known lifts.
SELECT exercise, display_name, weight_kg, reps
FROM (
  SELECT e.name AS exercise, u.display_name, s.weight_kg, s.reps,
         ROW_NUMBER() OVER (
           PARTITION BY e.id, u.id
           ORDER BY s.weight_kg * CASE WHEN s.reps = 1 THEN 1 ELSE 1 + s.reps / 30.0 END
                    DESC
         ) AS n
  FROM memberships m
  JOIN users u ON u.id = m.user_id
  JOIN workouts w ON w.user_id = m.user_id
  JOIN workout_sets s ON s.workout_id = w.id
  JOIN exercises e ON e.id = s.exercise_id
  WHERE m.group_id = :group_id
    AND m.share_lifts  -- its own switch: sharing percentages isn't sharing lifts
    AND e.owner_id IS NULL
    AND e.name = ANY(:names)
) best
WHERE n = 1
ORDER BY exercise,
         weight_kg * CASE WHEN reps = 1 THEN 1 ELSE 1 + reps / 30.0 END DESC,
         display_name
