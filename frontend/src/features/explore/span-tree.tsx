import type { components } from "@/api/schema";

type Span = components["schemas"]["SpanSummary"];

export function SpanTree({
	spans,
	selectedId,
	onSelect,
	timing,
}: {
	spans: Span[];
	selectedId: string | undefined;
	onSelect: (id: string) => void;
	timing?: (id: string) => React.ReactNode;
}) {
	const byId = new Map(spans.map((span) => [span.id, span]));
	const reached = new Set<string>();
	const childrenByParent = new Map<string, Span[]>();
	for (const span of spans) {
		if (span.parent_id) {
			const children = childrenByParent.get(span.parent_id) ?? [];
			children.push(span);
			childrenByParent.set(span.parent_id, children);
		}
	}
	function branch(span: Span, ancestors: Set<string>) {
		if (ancestors.has(span.id) || reached.has(span.id)) return null;
		reached.add(span.id);
		const path = new Set(ancestors).add(span.id);
		const children = (childrenByParent.get(span.id) ?? []).filter(
			(child) => !path.has(child.id),
		);
		return (
			<li key={span.id} className="border-t border-rule">
				<button
					type="button"
					aria-pressed={span.id === selectedId}
					className="grid grid-cols-[minmax(0,1fr)_30%_5rem] w-full items-center py-2 gap-2 px-1 text-left hover:bg-muted"
					onClick={() => onSelect(span.id)}
				>
					<span style={{ paddingLeft: Math.min(ancestors.size, 5) * 10 }}>
						{ancestors.size > 0 && (
							<span
								aria-hidden="true"
								className="inline-block border-b border-l border-body-muted size-2 mr-2 align-middle"
							/>
						)}
						{span.name}
					</span>
					{timing?.(span.id)}
				</button>
				{span.parent_id && !byId.has(span.parent_id) && (
					<p className="text-xs text-body-muted">
						Parent {span.parent_id} is not in this view
					</p>
				)}
				{children.length > 0 && (
					<ul>{children.map((child) => branch(child, path))}</ul>
				)}
			</li>
		);
	}
	const roots = spans.filter(
		(span) => !span.parent_id || !byId.has(span.parent_id),
	);
	const rendered = roots.map((span) => branch(span, new Set()));
	const remainder = spans
		.filter((span) => !reached.has(span.id))
		.map((span) => branch(span, new Set()));
	return (
		<ul aria-label="Span hierarchy">
			{rendered}
			{remainder}
		</ul>
	);
}
