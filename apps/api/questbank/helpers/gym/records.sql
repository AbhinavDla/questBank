-- The best set of each exercise, with its date. GROUP BY could give the maximum,
-- but not the row it came from. A single rep is its own max, like in rules.py.
SELECT exercise_id, name, weight_kg, reps, done_on
FROM (
  SELECT s.exercise_id, e.name, s.weight_kg, s.reps, w.done_on,
         ROW_NUMBER() OVER (
           PARTITION BY s.exercise_id
           ORDER BY s.weight_kg * CASE WHEN s.reps = 1 THEN 1 ELSE 1 + s.reps / 30.0 END
                    DESC, w.done_on
         ) AS place
  FROM workout_sets s
  JOIN workouts w ON w.id = s.workout_id
  JOIN exercises e ON e.id = s.exercise_id
  WHERE w.user_id = :user_id
) ranked
WHERE place = 1
ORDER BY name
