import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function TraceLookup({ onOpen }: { onOpen: (id: string) => void }) {
	const [value, setValue] = useState("");
	return (
		<form
			className="mt-4 flex flex-wrap items-end gap-2"
			onSubmit={(event) => {
				event.preventDefault();
				const id = value.trim();
				if (id) onOpen(id);
			}}
		>
			<label
				htmlFor="trace-lookup"
				className="flex min-w-0 flex-1 flex-col gap-1.5 text-xs font-medium text-body-muted"
			>
				Trace identifier
				<Input
					id="trace-lookup"
					className="h-9 rounded-sm bg-inset"
					value={value}
					onChange={(event) => setValue(event.target.value)}
					required
				/>
			</label>
			<Button className="h-9 rounded-sm" variant="outline" type="submit">
				Open trace
			</Button>
		</form>
	);
}
