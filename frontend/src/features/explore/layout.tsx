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
			<div className="mt-3 flex shrink-0 flex-wrap items-center gap-3 border-b border-rule pb-3 text-xs text-body-muted">
				<label>
					Trace panel width{" "}
					<input
						className="mx-2 align-middle accent-[#677732]"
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
					className="rounded border border-rule px-3 py-2 font-medium text-ink hover:bg-white/50 focus-visible:outline-2 focus-visible:outline-focus"
					type="button"
					onClick={() => setLayout({ ...layout, right: !layout.right })}
				>
					Move traces {layout.right ? "left" : "right"}
				</button>
				<button
					className="rounded border border-rule px-3 py-2 font-medium text-ink hover:bg-white/50 focus-visible:outline-2 focus-visible:outline-focus"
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
				className="explorer-layout grid gap-4 pt-4 min-[901px]:min-h-0 min-[901px]:flex-1"
				data-traces-right={layout.right}
				style={{ "--trace-width": `${layout.width}%` } as React.CSSProperties}
			>
				<div
					className={`${mobilePanel === "traces" ? "block" : "hidden"} min-w-0 border border-rule bg-[#f7f5ef] p-5 min-[901px]:block min-[901px]:overflow-y-auto ${layout.right ? "min-[901px]:order-2" : ""}`}
				>
					{traces}
				</div>
				<div
					id="trace-details"
					tabIndex={-1}
					className={`${mobilePanel === "details" ? "block" : "hidden"} min-w-0 border border-rule bg-[#f7f5ef] p-5 min-[901px]:block min-[901px]:overflow-y-auto`}
				>
					{details}
				</div>
			</div>
		</>
	);
}
