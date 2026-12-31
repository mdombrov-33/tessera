package launcher

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// Verify the downloaded draft against the same pins used on first launch.
func TestDraftRuntime(t *testing.T) {
	dir := os.Getenv("TESSERA_DRAFT_DIR")
	if dir == "" {
		t.Skip("set TESSERA_DRAFT_DIR to verify a downloaded release")
	}
	platform := runtime.GOOS + "_" + runtime.GOARCH
	pin, ok := runtimeDigests[platform]
	if !ok {
		t.Fatalf("unsupported platform %s", platform)
	}
	stem := "tessera_" + runtimeVersion[1:] + "_"
	name := stem + platform + "_standalone"
	if runtime.GOOS == "windows" {
		name += ".exe"
	}
	manifest, err := os.ReadFile(filepath.Join(dir, stem+"checksums.txt"))
	if err != nil {
		t.Fatal(err)
	}
	if err := checkRuntimeManifest(string(manifest), map[string]string{name: pin}); err != nil {
		t.Fatal(err)
	}
	file, err := os.Open(filepath.Join(dir, name))
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	hash := sha256.New()
	if _, err := io.Copy(hash, file); err != nil {
		t.Fatal(err)
	}
	if fmt.Sprintf("%x", hash.Sum(nil)) != pin {
		t.Fatalf("runtime differs from launcher pin for %s", platform)
	}
	t.Logf("Verified %s %s", name, pin)
}

func TestPublishedRuntime(t *testing.T) {
	if os.Getenv("TESSERA_CHECK_PUBLIC_RUNTIME") != "1" {
		t.Skip("release-go checks the live runtime before tagging")
	}
	tag := "runtime-" + runtimeVersion
	cmd := exec.Command("gh", "api", "repos/mdombrov-33/tessera/releases/tags/"+tag)
	cmd.Stderr = os.Stderr
	data, err := cmd.Output()
	if err != nil {
		t.Fatalf("required runtime %s unavailable: %v", tag, err)
	}
	var release struct {
		Draft  bool
		Assets []struct{ Name, State, Digest string }
	}
	if err := json.Unmarshal(data, &release); err != nil {
		t.Fatal(err)
	}
	if release.Draft {
		t.Fatalf("%s is still a draft", tag)
	}
	uploaded := map[string]string{}
	for _, asset := range release.Assets {
		if asset.State == "uploaded" {
			uploaded[asset.Name] = asset.Digest
		}
	}
	stem := "tessera_" + runtimeVersion[1:] + "_"
	checksums := stem + "checksums.txt"
	body, err := download(releases + "/" + tag + "/" + checksums)
	if err != nil {
		t.Fatal(err)
	}
	defer body.Close()
	manifest, err := io.ReadAll(io.LimitReader(body, 1<<20))
	if err != nil {
		t.Fatal(err)
	}
	if uploaded[checksums] != fmt.Sprintf("sha256:%x", sha256.Sum256(manifest)) {
		t.Fatalf("missing or changed checksums for %s", tag)
	}
	pins := map[string]string{}
	for platform, hash := range runtimeDigests {
		name := stem + platform + "_standalone"
		if platform == "windows_amd64" {
			name += ".exe"
		}
		pins[name] = hash
		if uploaded[name] != "sha256:"+hash {
			t.Errorf("missing or changed runtime asset %s", name)
		}
	}
	if err := checkRuntimeManifest(string(manifest), pins); err != nil {
		t.Fatal(err)
	}
}

func checkRuntimeManifest(manifest string, pins map[string]string) error {
	seen := map[string]bool{}
	for _, line := range strings.Split(manifest, "\n") {
		fields := strings.Fields(line)
		if len(fields) == 0 {
			continue
		}
		if len(fields) != 2 {
			return fmt.Errorf("malformed checksum entry")
		}
		name := fields[1]
		if seen[name] {
			return fmt.Errorf("duplicate checksum for %s", name)
		}
		seen[name] = true
		if pin, ok := pins[name]; ok && fields[0] != pin {
			return fmt.Errorf("checksum mismatch for %s", name)
		}
	}
	for name := range pins {
		if !seen[name] {
			return fmt.Errorf("missing checksum for %s", name)
		}
	}
	return nil
}

func TestRuntimeManifest(t *testing.T) {
	pins := map[string]string{"linux": "aaa", "windows.exe": "bbb"}
	for _, test := range []struct {
		name, manifest string
		valid          bool
	}{
		{"complete", "aaa  linux\nbbb  windows.exe\nccc  provenance.json\n", true},
		{"wrong", "aaa  linux\nccc  windows.exe\n", false},
		{"missing", "aaa  linux\n", false},
		{"duplicate", "aaa  linux\nbbb  windows.exe\naaa  linux\n", false},
	} {
		t.Run(test.name, func(t *testing.T) {
			if err := checkRuntimeManifest(test.manifest, pins); (err == nil) != test.valid {
				t.Fatalf("expected valid=%v, got %v", test.valid, err)
			}
		})
	}
}
