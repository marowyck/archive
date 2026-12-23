import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { ceiling, DailyChart } from "@/components/app/daily-chart";

test("the axis ends in a round number above the data", () => {
  expect([0, 3, 7, 12, 41, 60, 100, 1840].map(ceiling)).toEqual([4, 4, 10, 20, 50, 100, 100, 2000]);
});

test("the total is shown until a day is chosen", () => {
  render(<DailyChart title="Searches" days={[{ day: "2026-12-01", value: 2 }, { day: "2026-12-02", value: 5 }]} />);
  expect(screen.getByText("7")).toBeInTheDocument();
  expect(screen.getByText("In 2 days")).toBeInTheDocument();
});
