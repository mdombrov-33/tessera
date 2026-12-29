import type { components } from "@/api/schema";
import { SpanTree } from "./span-tree";

type Span = components["schemas"]["SpanSummary"];
export function SpanTimeline({
	spans,
	selectedId,
	onSelect,
}: {
	spans: Span[];
	selectedId?: string;
	onSelect: (id: string) => void;
}) {
	const timed = spans.flatMap((span) => {
		const start = Date.parse(span.started_at ?? "");
		const end = Date.parse(span.ended_at ?? "");
		return end >= start ? [{ id: span.id, start, end }] : [];
	});
	const byId = new Map(timed.map((t) => [t.id, t]));
	const min = Math.min(...timed.map((t) => t.start));
	const max = Math.max(...timed.map((t) => t.end));
	const scale = Math.max(1, max - min);
	const missing = spans.length - timed.length;
	return (
		<section aria-label="Operation timing">
			<p className="my-2 text-xs text-body-muted">
				Timing reflects this page only. Overlap does not imply causality.{" "}
				{missing > 0 && (
					<span>
						{missing} {missing === 1 ? "operation has" : "operations have"}{" "}
						timing unavailable.
					</span>
				)}
			</p>
			<SpanTree
				spans={spans.toSorted(
					(a, b) =>
						(byId.get(a.id)?.start ?? Infinity) -
						(byId.get(b.id)?.start ?? Infinity),
				)}
				selectedId={selectedId}
				onSelect={onSelect}
				timing={(id) => {
					const t = byId.get(id);
					return t ? (
						<>
							<span className="h-1.5 bg-muted rounded-sm overflow-hidden">
								<span
									className="block bg-primary h-full rounded-sm"
									style={{
										marginLeft: `${Math.min(99, ((t.start - min) / scale) * 100)}%`,
										width: `${Math.max(1, ((t.end - t.start) / scale) * 100)}%`,
									}}
								/>
							</span>
							<span className="text-right text-xs font-mono">
								{t.end - t.start} ms
							</span>
						</>
					) : (
						<span className="col-span-2 text-right text-xs text-body-muted">
							Unavailable
						</span>
					);
				}}
			/>
		</section>
	);
}
