import { Skeleton } from "./skeleton";
export function Pending({ label }: { label: string }) {
	return (
		<div role="status" className="pending grid gap-3 py-4">
			<span className="sr-only">{label}</span>
			<Skeleton className="h-4 w-2/3" />
			<Skeleton className="h-4 w-full" />
			<Skeleton className="h-4 w-4/5" />
		</div>
	);
}
