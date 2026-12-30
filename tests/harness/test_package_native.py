"""Inspect native packages in isolation without installing on the build host."""

import hashlib
import platform
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "tessera_0.1.0-alpha.3"
ARCH = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"


class NativeInstaller(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.release = Path(temp.name).resolve()
        system = platform.system().lower()
        self.stem = f"{PREFIX}_{system}_{ARCH}"
        self.binary = self.release / (
            self.stem + (".exe" if system == "windows" else "")
        )
        self.binary.write_bytes(b"fixture launcher")
        self.manifest = self.release / f"{PREFIX}_checksums.txt"
        self.manifest.write_text(
            f"{hashlib.sha256(b'fixture launcher').hexdigest()}  {self.binary.name}\n"
        )
        self.build = [sys.executable, ROOT / "scripts/package_native.py", self.release]

    def package(self, suffix):
        subprocess.run(self.build, check=True)
        artifact = self.release / (self.stem + suffix)
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        self.assertEqual(
            self.manifest.read_text().splitlines()[-1], f"{digest}  {artifact.name}"
        )
        return artifact

    def check_payload(self, root, destination):
        self.assertEqual(
            [path for path in root.rglob("*") if path.is_file()], [root / destination]
        )
        self.assertEqual((root / destination).read_bytes(), self.binary.read_bytes())
        self.assertEqual((root / destination).stat().st_mode & 0o777, 0o755)

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS")
    def test_mac_command(self):
        expanded = self.release / "expanded"
        subprocess.run(
            ["pkgutil", "--expand-full", self.package(".pkg"), expanded], check=True
        )
        info = ET.parse(expanded / "PackageInfo").getroot()
        self.assertEqual(info.get("identifier"), "com.github.mdombrov-33.tessera.cli")
        self.assertEqual(info.get("install-location"), "/usr/local/bin")
        self.assertEqual(info.get("version"), "0.1.0.3")
        self.check_payload(expanded / "Payload", "tessera")

    def test_damaged_launcher_is_not_distributed(self):
        original = self.manifest.read_bytes()
        self.binary.write_bytes(b"modified")
        result = subprocess.run(self.build, check=False, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checksum mismatch", result.stderr)
        self.assertEqual(original, self.manifest.read_bytes())

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS")
    def test_mac_refuses_homebrew_symlink(self):
        expanded = self.release / "expanded"
        subprocess.run(
            ["pkgutil", "--expand-full", self.package(".pkg"), expanded], check=True
        )
        target = self.release / "usr/local/bin"
        target.mkdir(parents=True)
        (target / "tessera").symlink_to(self.binary)
        result = subprocess.run(
            [expanded / "Scripts/preinstall", "package", target, self.release],
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)

    @unittest.skipUnless(sys.platform == "linux", "requires Linux")
    def test_debian_command(self):
        deb = self.package(".deb")
        payload = self.release / "payload"
        subprocess.run(["dpkg-deb", "--extract", deb, payload], check=True)
        self.check_payload(payload, "usr/bin/tessera")
        for field, value in [
            ("Package", "tessera"),
            ("Version", "0.1.0~alpha.3"),
            ("Architecture", ARCH),
        ]:
            actual = subprocess.check_output(
                ["dpkg-deb", "--field", deb, field], text=True
            )
            self.assertEqual(actual.strip(), value)

    @unittest.skipUnless(sys.platform == "win32", "requires Windows and WiX")
    def test_windows_command(self):
        msi = self.package(".msi")
        inspect = r"""
$ErrorActionPreference = 'Stop'
$installer = New-Object -ComObject WindowsInstaller.Installer
$db = $installer.OpenDatabase((Get-Item *.msi).FullName, 0)
foreach ($query in @('SELECT `FileName` FROM `File`',
                     'SELECT `Name`, `Value` FROM `Environment`',
                     'SELECT `Value` FROM `Property` WHERE `Property`=''ProductVersion''',
                     'SELECT `UpgradeCode` FROM `Upgrade`')) {
    $view = $db.OpenView($query)
    $view.Execute()
    while ($row = $view.Fetch()) {
        $row.StringData(1)
        if ($row.FieldCount -gt 1) { $row.StringData(2) }
    }
    $view.Close()
}
"""
        rows = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", inspect],
            cwd=msi.parent,
            text=True,
        ).splitlines()
        self.assertEqual(rows[0].split("|")[-1], "tessera.exe")
        self.assertTrue(rows[1].endswith("*PATH"))
        self.assertEqual(rows[2:4], ["[~];[INSTALLFOLDER]", "0.1.3"])
        self.assertEqual(set(rows[4:]), {"{410BA426-DC75-4F67-B84F-F23BF06EBFE8}"})
