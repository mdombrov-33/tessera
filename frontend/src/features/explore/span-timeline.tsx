import type { components } from "@/api/schema";

type Span = components["schemas"]["IngestSpan"];

export function SpanTimeline({
	spans,
	selectedId,
	onSelect,
}: {
	spans: Span[];
	selectedId: string | undefined;
	onSelect: (id: string) => void;
}) {
	const timed = spans.flatMap((span) => {
		const start = span.started_at ? Date.parse(span.started_at) : NaN;
		const end = span.ended_at ? Date.parse(span.ended_at) : NaN;
		return Number.isFinite(start) && Number.isFinite(end) && end >= start
			? [{ span, start, end }]
			: [];
	});
	const missing = spans.length - timed.length;
	const min = Math.min(...timed.map((x) => x.start));
	const max = Math.max(...timed.map((x) => x.end));
	return (
		<section aria-label="Operation timing" className="mt-5">
			<h3 className="font-bold">Timing</h3>
			<p className="text-xs text-body-muted">
				Timing is shown for operations on this page; it does not establish
				causality.
			</p>
			{timed.length === 0 && (
				<p>Timing is unavailable for operations in this view.</p>
			)}
			{missing > 0 && (
				<p>
					{missing} {missing === 1 ? "operation has" : "operations have"} timing
					unavailable.
				</p>
			)}
			<ul>
				{timed.map(({ span, start, end }) => (
					<li key={span.id} className="mt-2">
						<button
							type="button"
							aria-pressed={span.id === selectedId}
							onClick={() => onSelect(span.id)}
							className="underline focus-visible:outline-3 focus-visible:outline-focus"
						>
							{span.name} — {end - start} ms
						</button>
						<div
							aria-hidden="true"
							className="h-2 bg-rule"
							style={{
								marginLeft: `${max === min ? 0 : ((start - min) / (max - min)) * 100}%`,
								width: `${max === min ? 1 : Math.max(1, ((end - start) / (max - min)) * 100)}%`,
							}}
						/>
					</li>
				))}
			</ul>
		</section>
	);
}
