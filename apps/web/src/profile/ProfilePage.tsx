import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { useMe } from "../auth/useMe";
import { forgetWaitingSets } from "../gym/waitingSets";
import { Connections } from "./Connections";
import { FreezeDays } from "./FreezeDays";
import { Login } from "./Login";
import { turnOff } from "./push";
import { ProfileHeader } from "./ProfileHeader";
import { Reminders } from "./Reminders";
import { TimeZoneSelect } from "./TimeZoneSelect";
import { YourData } from "./YourData";

type User = components["schemas"]["UserOut"];
type Changes = components["schemas"]["ProfilePatch"];

const EQUIPMENT = ["barbell", "dumbbells", "machines", "cables", "bodyweight"];
const DIETS = [
  "vegetarian",
  "vegan",
  "halal",
  "kosher",
  "gluten_free",
  "dairy_free",
  "nut_free",
];

export function ProfilePage() {
  const me = useMe();
  // The form mounts only once the data is here, so its initial state is right.
  if (!me.data) return <p role="status">Loading…</p>;
  return (
    <>
      <ProfileHeader user={me.data} />
      <ProfileForm user={me.data} />
      <FreezeDays />
      <Reminders />
      <h2>More</h2>
      <ul className="grid gap-3">
        <li>
          <Link to="/appearance">Theme and appearance</Link>
        </li>
        <li>
          <Link to="/screen-time">Screen-time history</Link>
        </li>
        <li>
          <Link to="/workouts">Workouts and records</Link>
        </li>
        <li>
          <Link to="/applications">Applications</Link>
        </li>
        <li>
          <Link to="/kitchen">Shopping list and saved recipes</Link>
        </li>
      </ul>
      <Connections leetcode={me.data.leetcode_username} />
      <Login email={me.data.email} hasPassword={me.data.has_password} />
      <YourData />
    </>
  );
}

function ProfileForm({ user }: { user: User }) {
  const [form, setForm] = useState({
    display_name: user.display_name,
    timezone: user.timezone,
    units: user.units,
    week_start: user.week_start,
    equipment: user.equipment,
    diet_prefs: user.diet_prefs,
    leetcode_username: user.leetcode_username,
    money_stake_enabled: user.money_stake_enabled,
    hardcore_mode: user.hardcore_mode,
    screen_time_stake_enabled: user.screen_time_stake_enabled,
  });
  const set = (changes: Partial<typeof form>) => setForm({ ...form, ...changes });
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const save = useMutation({
    mutationFn: async () =>
      (await api.PATCH("/me", { body: form as Changes })).data!,
    onSuccess: async (updated) => {
      queryClient.setQueryData(["me"], updated);
      await queryClient.invalidateQueries({ queryKey: ["today"] }); // new midnight
    },
  });
  const logOut = useMutation({
    mutationFn: async () => {
      await turnOff().catch(() => {}); // the next person here isn't you
      return api.POST("/auth/logout");
    },
    onSuccess: () => {
      forgetWaitingSets();
      queryClient.clear(); // the next person must not see this user's data
      navigate("/login", { replace: true });
    },
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <h2 className="mt-0">About you</h2>
      <label>
        Name
        <input
          value={form.display_name}
          maxLength={40}
          onChange={(e) => set({ display_name: e.target.value })}
        />
      </label>
      <TimeZoneSelect value={form.timezone} onChange={(timezone) => set({ timezone })} />
      <label>
        Weights in
        <select value={form.units} onChange={(e) => set({ units: e.target.value })}>
          <option>kg</option>
          <option>lb</option>
        </select>
      </label>
      <label>
        Week starts on
        <select
          value={form.week_start}
          onChange={(e) => set({ week_start: Number(e.target.value) })}
        >
          <option value={1}>Monday</option>
          <option value={7}>Sunday</option>
        </select>
      </label>
      <Choices
        legend="Gym equipment you can use"
        all={EQUIPMENT}
        chosen={form.equipment}
        onChange={(equipment) => set({ equipment })}
      />
      <Choices
        legend="How you eat"
        all={DIETS}
        chosen={form.diet_prefs}
        onChange={(diet_prefs) => set({ diet_prefs })}
      />
      <label>
        LeetCode username (optional)
        <input
          value={form.leetcode_username}
          maxLength={40}
          autoCapitalize="none"
          onChange={(e) => set({ leetcode_username: e.target.value.trim() })}
        />
      </label>
      <label>
        <input
          type="checkbox"
          checked={form.money_stake_enabled}
          onChange={(e) => set({ money_stake_enabled: e.target.checked })}
        />
        Use money as a stake
      </label>
      <label>
        <input
          type="checkbox"
          checked={form.screen_time_stake_enabled}
          onChange={(e) => set({ screen_time_stake_enabled: e.target.checked })}
        />
        Use screen time as a stake
      </label>
      <label>
        <input
          type="checkbox"
          checked={form.hardcore_mode}
          onChange={(e) => set({ hardcore_mode: e.target.checked })}
        />
        Hardcore: 15 minutes of screen time, not 30, after a bad day
      </label>
      {save.isError && <p role="alert">{save.error.message}</p>}
      {save.isSuccess && <p role="status">Saved</p>}
      <button disabled={save.isPending}>Save</button>
      <button type="button" className="plain" onClick={() => logOut.mutate()}>
        Log out
      </button>
    </form>
  );
}

function Choices(props: {
  legend: string;
  all: string[];
  chosen: string[];
  onChange: (chosen: string[]) => void;
}) {
  const { all, chosen } = props;
  return (
    <fieldset>
      <legend>{props.legend}</legend>
      {all.map((name) => (
        <label key={name}>
          <input
            type="checkbox"
            checked={chosen.includes(name)}
            onChange={(e) =>
              props.onChange(
                e.target.checked
                  ? [...chosen, name]
                  : chosen.filter((other) => other !== name),
              )
            }
          />
          {name.replace("_", "-")}
        </label>
      ))}
    </fieldset>
  );
}
