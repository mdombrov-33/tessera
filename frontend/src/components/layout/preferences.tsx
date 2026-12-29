import { choices, resetAppearance, useAppearance } from "@/app/appearance";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
export function Preferences() {
	const values = useAppearance();
	return (
		<>
			{(Object.keys(choices) as (keyof typeof choices)[]).map((name) => (
				<fieldset key={name}>
					<legend className="mb-2 capitalize font-medium">{name}</legend>
					<div className="flex gap-1 flex-wrap">
						{choices[name].map((choice) => (
							<button
								key={choice}
								type="button"
								className="grow rounded-md border border-rule p-2 text-xs aria-pressed:border-primary"
								aria-pressed={values[name] === choice}
								onClick={() => useAppearance.setState({ [name]: choice })}
							>
								{name === "theme" && (
									<span
										data-theme={
											choice === "System"
												? window.matchMedia?.("(prefers-color-scheme: light)")
														.matches
													? "Paper"
													: "Graphite"
												: choice
										}
										className="mb-2 grid h-10 grid-cols-[24%_1fr] overflow-hidden rounded border border-rule bg-paper"
									>
										<span className="bg-inset" />
										<span className="m-2 border-y-4 border-rule">
											<span className="block h-1 mt-1 w-2/3 bg-primary" />
										</span>
									</span>
								)}
								{choice}
							</button>
						))}
					</div>
				</fieldset>
			))}
			<div className="border-t border-rule pt-4 flex items-center justify-between gap-2 flex-wrap">
				<span className="text-xs text-body-muted">
					<Kbd>⌘ / Ctrl</Kbd> <Kbd>K</Kbd> Commands
				</span>
				<Button variant="outline" onClick={resetAppearance}>
					Reset appearance
				</Button>
			</div>
		</>
	);
}
