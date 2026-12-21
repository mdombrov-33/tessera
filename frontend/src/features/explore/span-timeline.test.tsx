// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { SpanTimeline } from "./span-timeline";

test("shows timed operations and makes missing timing explicit", () => {
	const select = vi.fn();
	render(
		<SpanTimeline
			spans={[
				{
					id: "a",
					trace_id: "t",
					name: "Timed",
					started_at: "2025-01-01T00:00:00Z",
					ended_at: "2025-01-01T00:00:02Z",
				},
				{ id: "b", trace_id: "t", name: "Missing" },
			]}
			selectedId="a"
			onSelect={select}
		/>,
	);
	expect(screen.getByText(/1 operation.*timing unavailable/i)).toBeTruthy();
	const button = screen.getByRole("button", { name: /Timed/ });
	expect(button.getAttribute("aria-pressed")).toBe("true");
	fireEvent.click(button);
	expect(select).toHaveBeenCalledWith("a");
});
