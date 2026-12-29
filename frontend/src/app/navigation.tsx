import {
	type ComponentProps,
	createContext,
	useContext,
	useEffect,
} from "react";
// Keep evidence IDs as opaque strings, including numeric IDs and leading zeroes.
export const Navigation = createContext({
	search: undefined as string | undefined,
	go: (_path: string) => {},
	replace: (_path: string) => {},
});
export function LocalLink({
	href,
	onClick,
	...props
}: ComponentProps<"a"> & { href: string }) {
	const { go } = useContext(Navigation);
	return (
		<a
			{...props}
			href={href}
			onClick={(e) => {
				onClick?.(e);
				if (
					e.button !== 0 ||
					e.metaKey ||
					e.ctrlKey ||
					e.shiftKey ||
					e.altKey ||
					e.defaultPrevented
				)
					return;
				e.preventDefault();
				go(href);
			}}
		/>
	);
}

// Only unfiltered desktop entry points preview the first record. Explicit
// links and mobile list navigation always win.
export function useDesktopPreview(key: "trace" | "study", id?: string) {
	const { search, replace } = useContext(Navigation);
	useEffect(() => {
		if (
			search !== "" ||
			!id ||
			!window.matchMedia?.("(min-width: 901px)").matches ||
			window.location.search
		)
			return;
		replace(
			`${window.location.pathname}?${new URLSearchParams({ [key]: id })}`,
		);
	}, [id, key, search, replace]);
}
