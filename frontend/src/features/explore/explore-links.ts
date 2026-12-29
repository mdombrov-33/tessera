export function exploreLinks(url: URL) {
	function link(changes: Record<string, string | null>) {
		const next = new URLSearchParams(url.search);
		for (const [key, value] of Object.entries(changes)) {
			if (value === null) next.delete(key);
			else next.set(key, value);
		}
		const search = next.toString();
		return `${url.pathname}${search ? `?${search}` : ""}`;
	}

	const clearEvidence = { capture: null, span: null, spanAfter: null };
	const clearTrace = { ...clearEvidence, trace: null };
	const firstPage = { ...clearTrace, after: null };

	return {
		toggleScope: () =>
			link({
				...firstPage,
				scope: url.searchParams.get("scope") === "unscoped" ? null : "unscoped",
				session: null,
				sessionAfter: null,
			}),
		session: (session: string) => link({ ...firstPage, session }),
		sessionPage: (sessionAfter: string | null) => link({ sessionAfter }),
		showAll: () => link({ session: null, after: null }),
		showSession: (session: string) => link({ session, after: null }),
		filters: (prefix: string, outcome: string) =>
			link({ ...firstPage, prefix: prefix || null, outcome: outcome || null }),
		clearFilters: () => link({ prefix: null, outcome: null, after: null }),
		lookup: (trace: string) =>
			link({ ...clearEvidence, trace, session: null, after: null }),
		trace: (trace: string) => link({ ...clearEvidence, trace }),
		tracePage: (after: string | null) => link({ ...clearTrace, after }),
		capture: (capture: string) => link({ capture, spanAfter: null }),
		currentEvidence: () => link({ capture: null, spanAfter: null }),
		span: (span: string) => link({ span }),
		spanPage: (spanAfter: string | null) => link({ spanAfter, span: null }),
	};
}
