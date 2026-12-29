// @vitest-environment jsdom

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ExplorerLayout } from "./layout";

describe("explorer layout", () => {
	it("restores, changes and resets personal layout", () => {
		localStorage.clear();
		const view = render(
			<ExplorerLayout
				traces={<p>Trace list</p>}
				details={<p>Evidence details</p>}
				hasSelection
			/>,
		);
		fireEvent.click(screen.getByText("Layout"));
		fireEvent.change(screen.getByLabelText("Trace panel width"), {
			target: { value: "40" },
		});
		fireEvent.click(screen.getByRole("button", { name: "Move traces right" }));
		view.unmount();
		render(
			<ExplorerLayout
				traces={<p>Trace list</p>}
				details={<p>Evidence details</p>}
				hasSelection
			/>,
		);
		fireEvent.click(screen.getByText("Layout"));
		expect(
			(screen.getByLabelText("Trace panel width") as HTMLInputElement).value,
		).toBe("40");
		expect(
			screen.getByRole("button", { name: "Move traces left" }),
		).toBeTruthy();
		fireEvent.click(screen.getByRole("button", { name: "Reset layout" }));
		expect(
			(screen.getByLabelText("Trace panel width") as HTMLInputElement).value,
		).toBe("33");
	});
});
