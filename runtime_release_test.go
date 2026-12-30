package main

import (
	"encoding/json"
	"os"
	"os/exec"
	"testing"
)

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
	if uploaded[stem+"checksums.txt"] == "" {
		t.Fatalf("missing checksums for %s", tag)
	}
	for platform, hash := range runtimeDigests {
		name := stem + platform + "_standalone"
		if platform == "windows_amd64" {
			name += ".exe"
		}
		if uploaded[name] != "sha256:"+hash {
			t.Errorf("missing or changed runtime asset %s", name)
		}
	}
}
