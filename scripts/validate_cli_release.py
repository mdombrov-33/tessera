"""Validate the application image embedded in a CLI release build."""

import os
import re
import sys

image = os.environ.get("TESSERA_RELEASE_IMAGE", "")
snapshot = len(sys.argv) == 2 and sys.argv[1] == "true"
pattern = r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}"
runtimes = [os.environ.get("TESSERA_RUNTIME_" + arch, "") for arch in ("ARM64", "AMD64")]
descriptor = r"v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+:[0-9a-f]{64}:[0-9a-f]{64}:[0-9a-f]{64}"
if any(runtimes):
    if image or not all(re.fullmatch(descriptor, value) for value in runtimes):
        sys.exit("Set both platform-specific runtime descriptors without a registry image.")
elif (image and not re.fullmatch(pattern, image)) or (not image and not snapshot):
    print(
        "Set TESSERA_RELEASE_IMAGE to the versioned application image pinned by sha256 digest.",
        file=sys.stderr,
    )
    sys.exit(1)
