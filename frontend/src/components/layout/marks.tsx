type MarkProps = {
	size: number;
	className?: string;
	weight?: "regular" | "fill";
};
function Mark({ size, className, weight, path }: MarkProps & { path: string }) {
	return (
		<svg
			aria-hidden="true"
			width={size}
			height={size}
			viewBox="0 0 24 24"
			className={className}
			stroke="currentColor"
			strokeWidth={1.7}
			strokeLinejoin="round"
			strokeLinecap="round"
			fill={weight === "fill" ? "currentColor" : "none"}
		>
			<path d={path} />
		</svg>
	);
}
export function OverviewMark(props: MarkProps) {
	return (
		<Mark
			{...props}
			path="M3 4h7v7H3z M14 2h7v7h-7z M3 15h7v7H3z M14 13h7v7h-7z"
		/>
	);
}
export function TraceMark(props: MarkProps) {
	return (
		<Mark
			{...props}
			path="M3 3h5v5H3z M14 10h7v4h-7z M14 18h5v4h-5z M5.5 8v10q0 2 2 2H14 M5.5 10q0 2 2 2H14"
		/>
	);
}
export function StudyMark(props: MarkProps) {
	return (
		<Mark
			{...props}
			path="M3 4h4v4H3z M10 4h4v4h-4z M17 4h4v4h-4z M3 12h4v4H3z M10 12h4v4h-4z M3 20h18"
		/>
	);
}
export function CaptureMark(props: MarkProps) {
	return (
		<Mark
			{...props}
			path="M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M8 8h8v8H8z"
		/>
	);
}
