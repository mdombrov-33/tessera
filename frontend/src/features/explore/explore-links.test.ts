import { expect, test } from "vitest";
import { exploreLinks } from "./explore-links";

const path = "/projects/p/environments/e/explore";
const original = new URL(
	`https://example.test${path}?session=s&after=t&trace=old&capture=c&span=op&spanAfter=prev`,
);

test("trace selection retains the list position but exact lookup leaves the session", () => {
	const links = exploreLinks(original);
	expect(links.trace("new")).toBe(`${path}?session=s&after=t&trace=new`);
	expect(links.lookup("a+b")).toBe(`${path}?trace=a%2Bb`);
	expect(original.searchParams.get("capture")).toBe("c");
});

test("changing evidence versions retains the operation and resets its page", () => {
	const links = exploreLinks(original);
	expect(links.currentEvidence()).toBe(
		`${path}?session=s&after=t&trace=old&span=op`,
	);
	expect(links.capture("next")).toBe(
		`${path}?session=s&after=t&trace=old&capture=next&span=op`,
	);
});

test("scope and filter changes clear dependent selections", () => {
	const links = exploreLinks(original);
	expect(links.toggleScope()).toBe(`${path}?scope=unscoped`);
	expect(links.filters("run", "failed")).toBe(
		`${path}?session=s&prefix=run&outcome=failed`,
	);
	expect(links.session("other")).toBe(`${path}?session=other`);
});
