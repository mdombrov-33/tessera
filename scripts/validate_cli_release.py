"""Validate the application image embedded in a CLI release build."""

import os
import re
import sys

image = os.environ.get("TESSERA_RELEASE_IMAGE", "")
snapshot = len(sys.argv) == 2 and sys.argv[1] == "true"
pattern = r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}"
if (image and not re.fullmatch(pattern, image)) or (not image and not snapshot):
    print(
        "Set TESSERA_RELEASE_IMAGE to the versioned application image pinned by sha256 digest.",
        file=sys.stderr,
    )
    sys.exit(1)
