VERSION ?=
export VERSION

.PHONY: check release personal
check:
	just check

personal:
	python3 scripts/build_personal_runtime.py dist/personal-runtime
	python3 scripts/package_personal.py dist/personal-runtime dist/personal "$$VERSION"
	python3 scripts/smoke_personal_package.py dist/personal --check-init

release:
	python3 scripts/release_alpha.py
