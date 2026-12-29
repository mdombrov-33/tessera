import { createContext, type ReactNode, useEffect, useState } from "react";

export const ShowTrace = createContext(() => {});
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
	selection,
}: {
	traces: ReactNode;
	details: ReactNode;
	hasSelection: boolean;
	selection?: string | null;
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
	const [previous, setPrevious] = useState(selection);
	if (selection !== previous) {
		setPrevious(selection);
		setMobilePanel(hasSelection ? "details" : "traces");
	}
	return (
		<>
			<details className="absolute top-3 right-5 z-10 text-xs max-[900px]:hidden">
				<summary className="font-medium py-1">Layout</summary>
				<div className="absolute right-0 mt-2 grid gap-3 rounded-md border border-rule bg-popover shadow-xl p-4 w-60">
					<label>
						Trace panel width{" "}
						<input
							className="mx-2 align-middle accent-primary"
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
						className="rounded border border-rule px-3 py-2 font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-focus"
						type="button"
						onClick={() => setLayout({ ...layout, right: !layout.right })}
					>
						Move traces {layout.right ? "left" : "right"}
					</button>
					<button
						className="rounded border border-rule px-3 py-2 font-medium text-ink hover:bg-muted focus-visible:outline-2 focus-visible:outline-focus"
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
			</details>
			<div className="flex gap-1 p-2 text-[13px] border-b border-rule min-[901px]:hidden">
				<button
					type="button"
					className={
						mobilePanel === "traces"
							? "font-medium rounded px-3 py-1.5"
							: "px-3 text-body-muted"
					}
					aria-pressed={mobilePanel === "traces"}
					onClick={() => setMobilePanel("traces")}
				>
					Traces
				</button>
				<button
					type="button"
					className={
						mobilePanel === "details"
							? "font-medium rounded px-3 py-1.5"
							: "px-3 text-body-muted"
					}
					aria-pressed={mobilePanel === "details"}
					onClick={() => setMobilePanel("details")}
				>
					Trace details
				</button>
			</div>
			<div
				className="explorer-layout grid min-h-0 flex-1 grid-rows-[minmax(0,1fr)]"
				data-traces-right={layout.right}
				style={{ "--trace-width": `${layout.width}%` } as React.CSSProperties}
			>
				<div
					className={`${mobilePanel === "traces" ? "block" : "hidden"} min-w-0 overflow-y-auto p-4 min-[901px]:block ${layout.right ? "min-[901px]:order-3" : ""}`}
				>
					<ShowTrace.Provider value={() => setMobilePanel("details")}>
						{traces}
					</ShowTrace.Provider>
				</div>
				<div className="relative hidden min-[901px]:block border-l border-rule order-1">
					<div
						role="presentation"
						className="absolute inset-y-0 -left-1 w-2 cursor-col-resize touch-none hover:bg-primary/40"
						onPointerDown={(event) =>
							event.currentTarget.setPointerCapture(event.pointerId)
						}
						onPointerMove={(event) => {
							const target = event.currentTarget;
							if (!target.hasPointerCapture(event.pointerId)) return;
							const rect = target
								.closest(".explorer-layout")
								?.getBoundingClientRect();
							if (!rect) return;
							const percent = Math.round(
								(100 * (event.clientX - rect.left)) / rect.width,
							);
							setLayout({
								...layout,
								width: Math.max(
									25,
									Math.min(50, layout.right ? 100 - percent : percent),
								),
							});
						}}
					/>
				</div>
				<div
					id="trace-details"
					tabIndex={-1}
					className={`${mobilePanel === "details" ? "block" : "hidden"} ${layout.right ? "" : "order-2"} min-w-0 overflow-y-auto p-5 min-[901px]:block min-[901px]:px-7`}
				>
					{details}
				</div>
			</div>
		</>
	);
}
