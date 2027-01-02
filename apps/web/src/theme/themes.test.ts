import css from "./themes.css?raw";
import { describe, expect, test } from "vitest";
import { THEMES } from "./useTheme";


/** { ink: ["#17211d", "#e9eeeb"], … }: each colour in light and in dark mode. */
function colours(theme: string) {
  const block = css.split(`[data-theme="${theme}"] {`)[1].split("}")[0];
  const found = block.matchAll(/--color-(\w+): light-dark\((#\w{6}), (#\w{6})\)/g);
  return Object.fromEntries([...found].map(([, name, light, dark]) => [name, [light, dark]]));
}

/** How bright a colour looks to us, from 0 to 1. The formula is from WCAG. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((at) => {
    const value = parseInt(hex.slice(at, at + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(one: string, two: string): number {
  const [dark, light] = [luminance(one), luminance(two)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
}

const TEXT = ["ink", "muted", "brand", "risk", "bad"];
const PAIRS = [
  ...TEXT.flatMap((text) => [
    [text, "page"],
    [text, "card"],
  ]),
  ["onbrand", "brand"],
];

describe.each(THEMES.map((theme) => theme.id))("%s", (theme) => {
  const found = colours(theme);
  const needed = theme === "contrast" ? 7 : 4.5; // WCAG AAA, and AA

  test.each(PAIRS)("%s on %s can be read, in light and in dark", (text, ground) => {
    for (const mode of [0, 1]) {
      const ratio = contrast(found[text][mode], found[ground][mode]);
      expect(ratio, `${found[text][mode]} on ${found[ground][mode]}`).toBeGreaterThanOrEqual(needed);
    }
  });

  test("the bars in the money chart stand out from the card", () => {
    for (const mode of [0, 1]) {
      expect(contrast(found.locked[mode], found.card[mode])).toBeGreaterThanOrEqual(3);
    }
  });
});
