/** What the API's words are called on screen. */
export const TASK_TYPES: Record<string, string> = {
  gym: "Gym",
  internships: "Internships",
  cooking: "Cooking",
  general: "General",
};

export const METHODS: Record<string, string> = {
  photo: "Photo check-in",
  leetcode: "LeetCode",
  application_log: "Application log",
  meal_photo: "Meal photo",
  timer: "Timer",
  honor: "Honor",
};

/** How hard each proof is to fake. */
export const STRENGTH: Record<string, string> = {
  photo: "Strong",
  leetcode: "Strong",
  application_log: "Medium",
  meal_photo: "Medium",
  timer: "Medium",
  honor: "Honor",
};

export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
