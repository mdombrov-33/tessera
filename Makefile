VERSION ?=
export VERSION

.PHONY: check package release personal
check:
	just check

package:
	python3 scripts/package_release.py "$$VERSION"

personal:
	python3 scripts/build_personal_runtime.py dist/personal-runtime
	python3 scripts/package_personal.py dist/personal-runtime dist/personal "$$VERSION"
	python3 scripts/smoke_personal_package.py dist/personal
	python3 scripts/package_native.py dist/personal

release:
	@python3 -c 'import os,re,sys; sys.exit(0 if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+",os.environ["VERSION"]) else "Use VERSION=v0.1.0-alpha.1")'
	@test -z "$$(git status --porcelain)" || (echo "Commit changes first" && exit 1)
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse @{upstream})" || (echo "Push the reviewed commit first" && exit 1)
	@sh scripts/release_candidate.sh "$$(git rev-parse HEAD)" "$$VERSION"
	git tag -a "$$VERSION" -m "Tessera $$VERSION"
	git push origin "refs/tags/$$VERSION"
