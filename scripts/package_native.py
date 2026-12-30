"""Build an OS installer from the host's verified Tessera launcher."""

import argparse
import hashlib
import platform
import re
import subprocess
import tempfile
from pathlib import Path


def build_mac(work, output, data, version):
    root = work / "payload"
    root.mkdir()
    launcher = root / "tessera"
    launcher.write_bytes(data)
    launcher.chmod(0o755)
    scripts = work / "scripts"
    scripts.mkdir()
    guard = scripts / "preinstall"
    guard.write_text("""#!/bin/sh
set -eu
command="$3/usr/local/bin/tessera"
if [ -L "$command" ] || { [ -e "$command" ] &&
    ! /usr/sbin/pkgutil --volume "$3" --pkg-info com.github.mdombrov-33.tessera.cli >/dev/null; }; then
    echo "Remove the existing Tessera command using its original installer first." >&2
    exit 1
fi
""")
    guard.chmod(0o755)
    subprocess.run(
        [
            "pkgbuild",
            "--scripts",
            scripts,
            "--root",
            root,
            "--install-location",
            "/usr/local/bin",
            "--identifier",
            "com.github.mdombrov-33.tessera.cli",
            "--version",
            version.replace("-alpha.", "."),
            output,
        ],
        check=True,
    )


def build_debian(work, output, data, version, arch):
    root = work / "payload"
    launcher = root / "usr/bin/tessera"
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes(data)
    launcher.chmod(0o755)
    control = root / "DEBIAN/control"
    control.parent.mkdir()
    control.write_text(
        f"""Package: tessera
Version: {version.replace("-", "~")}
Architecture: {arch}
Maintainer: Tessera <mdombrov-33@users.noreply.github.com>
Description: Tessera personal workbench launcher
"""
    )
    subprocess.run(
        ["dpkg-deb", "--root-owner-group", "--build", root, output], check=True
    )


def build_windows(work, output, data, version):
    # MSI compares three numeric fields. Reserve 100 slots per patch for alphas.
    base, alpha = version.split("-alpha.")
    major, minor, patch = map(int, base.split("."))
    build = patch * 100 + int(alpha)
    if max(major, minor) > 255 or build > 65535 or int(alpha) >= 100:
        raise ValueError("version outside the MSI alpha range")
    (work / "tessera.exe").write_bytes(data)
    (work / "launcher.wxs").write_text(
        f"""<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs">
  <Package Name="Tessera" Manufacturer="Tessera" Version="{major}.{minor}.{build}"
           UpgradeCode="410BA426-DC75-4F67-B84F-F23BF06EBFE8" Scope="perMachine">
    <MajorUpgrade Schedule="afterInstallInitialize"
                  DowngradeErrorMessage="A newer Tessera launcher is installed." />
    <MediaTemplate EmbedCab="yes" />
    <StandardDirectory Id="ProgramFiles64Folder">
      <Directory Id="INSTALLFOLDER" Name="Tessera">
        <Component Id="Launcher" Guid="A43C84C7-DB25-43A8-95AE-AD21B6F0CDA2">
          <File Source="tessera.exe" KeyPath="yes" />
          <Environment Id="CommandPath" Name="PATH" Value="[INSTALLFOLDER]"
                       Action="set" Part="last" System="yes" Permanent="no" />
        </Component>
      </Directory>
    </StandardDirectory>
    <Feature Id="Main">
      <ComponentRef Id="Launcher" />
    </Feature>
  </Package>
</Wix>
"""
    )
    subprocess.run(
        ["wix", "build", "-arch", "x64", "launcher.wxs", "-o", output.name],
        cwd=work,
        check=True,
    )
    output.write_bytes((work / output.name).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    release = parser.parse_args().release.resolve()
    (manifest,) = release.glob("tessera_*_checksums.txt")
    match = re.fullmatch(
        r"tessera_(\d+\.\d+\.\d+-alpha\.\d+)_checksums.txt", manifest.name
    )
    if not match:
        parser.error("expected an alpha release checksum manifest")
    version = match[1]
    system = platform.system().lower()
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64", "amd64": "amd64"}[
        platform.machine().lower()
    ]
    stem = f"tessera_{version}_{system}_{arch}"
    binary = release / (stem + (".exe" if system == "windows" else ""))
    data = binary.read_bytes()
    entries = [line.split(maxsplit=1) for line in manifest.read_text().splitlines()]
    hashes = [digest for digest, name in entries if name == binary.name]
    if not data or hashes != [hashlib.sha256(data).hexdigest()]:
        parser.error(f"checksum mismatch for {binary.name}")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp).resolve()
        suffix = {"darwin": ".pkg", "linux": ".deb", "windows": ".msi"}[system]
        output = release / (stem + suffix)
        if output.exists() or any(name == output.name for _, name in entries):
            parser.error(f"installer already exists for {stem}")
        if system == "linux":
            build_debian(work, output, data, version, arch)
        elif system == "darwin":
            build_mac(work, output, data, version)
        elif arch == "amd64":
            build_windows(work, output, data, version)
        else:
            parser.error("Windows requires AMD64")
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        with manifest.open("a", newline="\n") as stream:
            stream.write(f"{digest}  {output.name}\n")


if __name__ == "__main__":
    main()
