VERSION ?=
export VERSION

.PHONY: check package release
check:
	just check

package:
	python3 scripts/package_release.py "$$VERSION"

release:
	@python3 -c 'import os,re,sys; sys.exit(0 if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+",os.environ["VERSION"]) else "Use VERSION=v0.1.0-alpha.1")'
	@test -z "$$(git status --porcelain)" || (echo "Commit changes first" && exit 1)
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse @{upstream})" || (echo "Push the reviewed commit first" && exit 1)
	gh pr checks --required
	git tag -a "$$VERSION" -m "Tessera $$VERSION"
	git push origin "refs/tags/$$VERSION"
