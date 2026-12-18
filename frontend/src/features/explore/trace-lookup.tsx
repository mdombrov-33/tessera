import { useState } from "react";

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
			<label className="flex flex-col gap-1 text-sm">
				Trace identifier
				<input
					className="border border-rule px-2 py-1"
					value={value}
					onChange={(event) => setValue(event.target.value)}
					required
				/>
			</label>
			<button className="border border-rule px-3 py-1 underline" type="submit">
				Open trace
			</button>
		</form>
	);
}
