import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { SubmitEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { signIn } from "@/features/identity/identity-api";

export function SignIn() {
	const queryClient = useQueryClient();
	const login = useMutation({
		mutationFn: ({
			username,
			password,
		}: {
			username: string;
			password: string;
		}) => signIn(username, password),
		onSuccess: async () => {
			await queryClient.invalidateQueries({ queryKey: ["identity"] });
			await queryClient.invalidateQueries({ queryKey: ["projects"] });
		},
	});
	function submit(event: SubmitEvent<HTMLFormElement>) {
		event.preventDefault();
		const form = new FormData(event.currentTarget);
		login.mutate({
			username: String(form.get("username")),
			password: String(form.get("password")),
		});
	}
	return (
		<section className="max-w-sm mx-auto py-12">
			<h2 className="mb-3 font-editorial text-2xl font-bold">
				Sign in to your workspace
			</h2>
			<p className="mb-6 text-sm text-body-muted">
				{window.location.hostname === "localhost" ? (
					<>
						For a local installation, run <code>tessera open</code> in your
						project.
					</>
				) : (
					"Use your workspace account."
				)}
			</p>
			<form onSubmit={submit} className="grid gap-4">
				<label className="grid gap-2 text-sm font-bold" htmlFor="username">
					Username
					<Input
						id="username"
						name="username"
						autoComplete="username"
						required
						maxLength={255}
					/>
				</label>
				<label className="grid gap-2 text-sm font-bold" htmlFor="password">
					Password
					<Input
						id="password"
						name="password"
						type="password"
						autoComplete="current-password"
						required
						maxLength={1024}
					/>
				</label>
				{login.isError && (
					<p role="alert" className="text-sm text-destructive">
						{login.error.message}
					</p>
				)}
				<Button
					type="submit"
					disabled={login.isPending}
					className="w-full h-10"
				>
					{login.isPending ? "Signing in…" : "Sign in"}
				</Button>
			</form>
		</section>
	);
}
