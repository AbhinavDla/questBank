import { useEffect } from "react";
import type { Recipe } from "./CookingHelper";

export function CookMode(props: {
  recipe: Recipe;
  saved: boolean;
  onSave: () => void;
  onClose: () => void;
}) {
  const { recipe } = props;
  useScreenOn();
  return (
    <section>
      <button className="plain -ml-4" onClick={props.onClose}>
        Back to the recipes
      </button>
      <h2 className="mt-2">{recipe.title}</h2>
      <p className="text-muted">{recipe.minutes} minutes</p>
      <h3 className="mt-4 font-semibold">Ingredients</h3>
      <ul>
        {recipe.ingredients.map((ingredient) => (
          <li key={ingredient}>
            <label>
              <input type="checkbox" />
              {ingredient}
            </label>
          </li>
        ))}
      </ul>
      <h3 className="mt-4 font-semibold">Steps</h3>
      <ol className="grid list-decimal gap-3 pl-6 text-lg">
        {recipe.steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <div className="mt-4 flex gap-2">
        <button onClick={cooked}>I cooked it</button>
        <button className="quiet" onClick={props.onSave}>
          {props.saved ? "Remove from saved" : "Save recipe"}
        </button>
      </div>
    </section>
  );
}

const cooked = () =>
  document.getElementById("check-in")?.scrollIntoView({ behavior: "smooth" });

/** Floury hands can't wake a phone. Not every browser can do this. */
function useScreenOn() {
  useEffect(() => {
    let lock: WakeLockSentinel | undefined;
    let closed = false;
    navigator.wakeLock?.request("screen").then(
      (given) => {
        if (closed) void given.release();
        else lock = given;
      },
      () => {}, // a low battery can refuse it, and that's fine
    );
    return () => {
      closed = true;
      void lock?.release();
    };
  }, []);
}
