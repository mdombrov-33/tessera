#!/usr/bin/env python3
"""Generate an SBOM and vulnerability report for one candidate image platform."""

import argparse
import collections
import json
import re
import subprocess
from pathlib import Path

IMAGE = re.compile(r"[a-z0-9][a-z0-9._:/-]*@sha256:[0-9a-f]{64}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument(
        "--platform", required=True, choices=("linux/amd64", "linux/arm64")
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="new report directory"
    )
    parser.add_argument("--trivy", default="trivy", help="Trivy v0.77.0 executable")
    parser.add_argument("--cache-dir", type=Path, help="optional Trivy cache directory")
    args = parser.parse_args()
    if not IMAGE.fullmatch(args.image):
        parser.error("--image must be pinned by sha256 digest")
    version = subprocess.check_output([args.trivy, "--version"], text=True)
    if not re.search(r"^Version:\s+0\.77\.0\s*$", version, re.MULTILINE):
        parser.error("Trivy v0.77.0 is required")
    output = args.output.absolute()
    output.mkdir(parents=True, exist_ok=False)
    sbom = output / "sbom.cyclonedx.json"
    report = output / "vulnerabilities.json"
    common = [args.trivy]
    if args.cache_dir:
        common += ["--cache-dir", str(args.cache_dir)]
    common += ["image", "--image-src", "docker", "--platform", args.platform]
    subprocess.run(
        common + ["--format", "cyclonedx", "--output", str(sbom), args.image],
        check=True,
    )
    subprocess.run(
        common
        + [
            "--scanners",
            "vuln",
            "--format",
            "json",
            "--output",
            str(report),
            args.image,
        ],
        check=True,
    )
    bom = json.loads(sbom.read_text())
    results = json.loads(report.read_text())
    scan_results = results.get("Results", [])
    if bom.get("bomFormat") != "CycloneDX" or not isinstance(scan_results, list):
        raise ValueError("scanner produced an invalid or incomplete report")
    image_config = results.get("Metadata", {}).get("ImageConfig", {})
    os_name, architecture = args.platform.split("/")
    if (
        results.get("ArtifactName") != args.image
        or image_config.get("os") != os_name
        or image_config.get("architecture") != architecture
    ):
        raise ValueError(
            "scanner report does not match the requested image and platform"
        )
    findings = [
        finding
        for target in scan_results
        for finding in target.get("Vulnerabilities", [])
    ]
    counts = collections.Counter(
        finding.get("Severity", "UNKNOWN") for finding in findings
    )
    distinct = {
        severity: len(
            {
                finding["VulnerabilityID"]
                for finding in findings
                if finding.get("Severity", "UNKNOWN") == severity
                and finding.get("VulnerabilityID")
            }
        )
        for severity in counts
    }
    summary = {
        "image": args.image,
        "platform": args.platform,
        "scanner": "Trivy 0.77.0",
        "findings": dict(counts),
        "distinct_vulnerability_ids": distinct,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print("Scan completed; findings require review and are not a release approval.")


if __name__ == "__main__":
    main()
