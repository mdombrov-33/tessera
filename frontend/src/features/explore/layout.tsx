import { type ReactNode, useEffect, useState } from "react";

const key = "tessera.explore.layout.v1";
type Layout = { width: number; right: boolean };
const initial: Layout = { width: 33, right: false };
function load(): Layout {
	try {
		const value: unknown = JSON.parse(localStorage.getItem(key) ?? "null");
		if (
			value &&
			typeof value === "object" &&
			"width" in value &&
			"right" in value &&
			typeof value.width === "number" &&
			Number.isFinite(value.width) &&
			value.width >= 25 &&
			value.width <= 50 &&
			typeof value.right === "boolean"
		)
			return { width: value.width, right: value.right };
	} catch {
		/* Storage may be unavailable or invalid. */
	}
	return initial;
}
export function ExplorerLayout({
	traces,
	details,
	hasSelection,
}: {
	traces: ReactNode;
	details: ReactNode;
	hasSelection: boolean;
}) {
	const [layout, setLayout] = useState(load);
	const [mobilePanel, setMobilePanel] = useState(
		hasSelection ? "details" : "traces",
	);
	useEffect(() => {
		try {
			localStorage.setItem(key, JSON.stringify(layout));
		} catch {
			/* Layout remains usable without storage. */
		}
	}, [layout]);
	return (
		<>
			<div className="mt-6 flex flex-wrap items-center gap-3 text-sm">
				<label>
					Trace panel width{" "}
					<input
						aria-label="Trace panel width"
						type="range"
						min="25"
						max="50"
						value={layout.width}
						onChange={(e) =>
							setLayout({ ...layout, width: Number(e.target.value) })
						}
					/>{" "}
					{layout.width}%
				</label>
				<button
					className="underline"
					type="button"
					onClick={() => setLayout({ ...layout, right: !layout.right })}
				>
					Move traces {layout.right ? "left" : "right"}
				</button>
				<button
					className="underline"
					type="button"
					onClick={() => setLayout(initial)}
				>
					Reset layout
				</button>
				<a
					className="hidden underline min-[901px]:inline"
					href="#trace-details"
				>
					Skip to trace details
				</a>
			</div>
			<div className="mt-4 flex gap-4 text-sm min-[901px]:hidden">
				<button
					type="button"
					className={
						mobilePanel === "traces" ? "font-bold underline" : "underline"
					}
					aria-pressed={mobilePanel === "traces"}
					onClick={() => setMobilePanel("traces")}
				>
					Traces
				</button>
				<button
					type="button"
					className={
						mobilePanel === "details" ? "font-bold underline" : "underline"
					}
					aria-pressed={mobilePanel === "details"}
					onClick={() => setMobilePanel("details")}
				>
					Trace details
				</button>
			</div>
			<div
				className="explorer-layout grid gap-8 pt-6"
				data-traces-right={layout.right}
				style={{ "--trace-width": `${layout.width}%` } as React.CSSProperties}
			>
				<div
					className={`${mobilePanel === "traces" ? "block" : "hidden"} min-[901px]:block ${layout.right ? "min-[901px]:order-2" : ""}`}
				>
					{traces}
				</div>
				<div
					id="trace-details"
					tabIndex={-1}
					className={`${mobilePanel === "details" ? "block" : "hidden"} min-[901px]:block`}
				>
					{details}
				</div>
			</div>
		</>
	);
}
