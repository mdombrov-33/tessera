// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { TraceLookup } from "./trace-lookup";

test("opens an exact trace identifier without surrounding whitespace", () => {
	const open = vi.fn();
	render(<TraceLookup onOpen={open} />);
	fireEvent.change(screen.getByLabelText("Trace identifier"), {
		target: { value: " trace-123 " },
	});
	fireEvent.click(screen.getByRole("button", { name: "Open trace" }));
	expect(open).toHaveBeenCalledWith("trace-123");
});
