"use client";

import VariableProximity from "../reactbits/VariableProximity";

const REST = "'wght' 400, 'ELXP' 0, 'ELSH' 0, 'CRSV' 0";
const NEAR = "'wght' 800, 'ELXP' 60, 'ELSH' 60, 'CRSV' 0";

/** The letters open like holes in a punched card as the pointer passes. */
export function Title() {
  return (
    <h1 className="display text-[clamp(3.2rem,9vw,8rem)]">
      {["Ask the page.", "Check the page."].map((label) => (
        <VariableProximity key={label} label={label} className="!block" fromFontVariationSettings={REST} toFontVariationSettings={NEAR} toColor="var(--color-lavender)" radius={160} falloff="gaussian" idleWave />
      ))}
    </h1>
  );
}
