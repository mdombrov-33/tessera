// @vitest-environment jsdom

import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { SpanTree } from "./span-tree";

test("shows missing parent and selects an operation", () => {
	const onSelect = vi.fn();
	render(
		<SpanTree
			spans={[
				{
					id: "child",
					trace_id: "trace",
					name: "Operation",
					parent_id: "missing",
				},
			]}
			selectedId={undefined}
			onSelect={onSelect}
		/>,
	);
	expect(screen.getByText("Parent missing is not in this view")).toBeTruthy();
	fireEvent.click(screen.getByRole("button", { name: "Operation" }));
	expect(onSelect).toHaveBeenCalledWith("child");
});
