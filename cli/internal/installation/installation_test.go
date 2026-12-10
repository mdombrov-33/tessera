package installation

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestCreateGeneratesPrivateDistinctCredentials(t *testing.T) {
	parent := t.TempDir()
	var configs []string
	for _, name := range []string{"first", "second"} {
		path := filepath.Join(parent, name)
		if _, err := Create(path, parent, 8443, "sha256:"+strings.Repeat("a", 64)); err != nil {
			t.Fatal(err)
		}
		settings := filepath.Join(path, ".env")
		data, err := os.ReadFile(settings)
		if err != nil {
			t.Fatal(err)
		}
		configs = append(configs, string(data))
		if !strings.Contains(string(data), "TESSERA_DATABASE_URL=postgresql://") {
			t.Fatal("missing database configuration")
		}
		if runtime.GOOS != "windows" {
			info, err := os.Stat(settings)
			if err != nil || info.Mode().Perm() != 0o600 {
				t.Fatalf("settings must be private: %v, %v", info, err)
			}
		}
	}
	if configs[0] == configs[1] {
		t.Fatal("installations must have distinct database credentials")
	}
}

func TestCreatePinsImageAndRejectsInvalidID(t *testing.T) {
	parent := t.TempDir()
	directory := filepath.Join(parent, "installation")
	if _, err := Create(directory, parent, 8443, "tessera:local"); err == nil {
		t.Fatal("accepted a mutable image tag")
	}
	image := "sha256:" + strings.Repeat("a", 64)
	if _, err := Create(directory, parent, 8443, image); err != nil {
		t.Fatal(err)
	}
	saved, err := readManifest(directory)
	if err != nil || saved.Image != image {
		t.Fatalf("image was not recorded: %v", err)
	}
	config, err := os.ReadFile(filepath.Join(directory, "compose.yaml"))
	if err != nil || strings.Count(string(config), "image: "+image) != 4 || strings.Contains(string(config), "image: tessera:local") {
		t.Fatalf("application services do not use the pinned image: %v", err)
	}
}

func TestPrerequisitesUseSavedImageOnRestart(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("test uses a shell executable")
	}
	parent := t.TempDir()
	image := "sha256:" + strings.Repeat("a", 64)
	directory := filepath.Join(parent, "installation")
	if _, err := Create(directory, parent, 8443, image); err != nil {
		t.Fatal(err)
	}
	log := filepath.Join(parent, "docker.log")
	script := "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$TEST_DOCKER_LOG\"\ncase \"$*\" in *'image inspect'*) printf '%s\\n' \"$TEST_IMAGE\";; esac\n"
	if err := os.WriteFile(filepath.Join(parent, "docker"), []byte(script), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", parent+string(os.PathListSeparator)+os.Getenv("PATH"))
	t.Setenv("TEST_DOCKER_LOG", log)
	t.Setenv("TEST_IMAGE", image)
	if got, err := CheckPrerequisites(context.Background(), directory); err != nil || got != image {
		t.Fatalf("saved image could not be resolved: %s %v", got, err)
	}
	data, err := os.ReadFile(log)
	if err != nil || !strings.Contains(string(data), "image inspect "+image) || strings.Contains(string(data), "tessera:local") {
		t.Fatalf("restart did not use saved image: %s %v", data, err)
	}
	t.Setenv("TEST_IMAGE", "sha256:"+strings.Repeat("b", 64))
	if _, err := CheckPrerequisites(context.Background(), directory); err == nil {
		t.Fatal("accepted an image different from the saved image")
	}
}

func TestLegacyInstallationStillUsesLocalTag(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("test uses a shell executable")
	}
	parent := t.TempDir()
	directory := filepath.Join(parent, "installation")
	image := "sha256:" + strings.Repeat("a", 64)
	if _, err := Create(directory, parent, 8443, image); err != nil {
		t.Fatal(err)
	}
	metadata, err := json.Marshal(manifest{Version: 1, Workspace: parent, Port: 8443})
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(directory, "installation.json"), metadata, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(directory, "compose.yaml"), compose, 0o600); err != nil {
		t.Fatal(err)
	}
	log := filepath.Join(parent, "docker.log")
	script := "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$TEST_DOCKER_LOG\"\ncase \"$*\" in *'image inspect'*) printf '%s\\n' \"$TEST_IMAGE\";; esac\n"
	if err := os.WriteFile(filepath.Join(parent, "docker"), []byte(script), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", parent+string(os.PathListSeparator)+os.Getenv("PATH"))
	t.Setenv("TEST_DOCKER_LOG", log)
	t.Setenv("TEST_IMAGE", image)
	if _, err := CheckPrerequisites(context.Background(), directory); err != nil {
		t.Fatalf("legacy installation prerequisites failed: %v", err)
	}
	data, err := os.ReadFile(log)
	if err != nil || !strings.Contains(string(data), "image inspect tessera:local") {
		t.Fatalf("legacy image tag was not checked: %s %v", data, err)
	}
}

func TestReleaseImageIsPulledAndRecordedForRestart(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("test uses a shell executable")
	}
	parent := t.TempDir()
	image := "registry.example/tessera@sha256:" + strings.Repeat("b", 64)
	id := "sha256:" + strings.Repeat("a", 64)
	log := filepath.Join(parent, "docker.log")
	marker := filepath.Join(parent, "pulled")
	script := "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$TEST_DOCKER_LOG\"\ncase \"$1 $2\" in 'image inspect') test -f \"$TEST_MARKER\" || exit 1; printf '%s\\n' \"$TEST_IMAGE\";; 'pull '*) touch \"$TEST_MARKER\";; esac\n"
	if err := os.WriteFile(filepath.Join(parent, "docker"), []byte(script), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", parent+string(os.PathListSeparator)+os.Getenv("PATH"))
	t.Setenv("TEST_DOCKER_LOG", log)
	t.Setenv("TEST_MARKER", marker)
	t.Setenv("TEST_IMAGE", id)
	originalImage, originalBuild := releaseImage, releaseBuild
	t.Cleanup(func() { releaseImage, releaseBuild = originalImage, originalBuild })
	releaseImage, releaseBuild = image, "true"
	got, err := CheckPrerequisites(context.Background(), "")
	if err != nil || got != image {
		t.Fatalf("release image was not pulled: %s %v", got, err)
	}
	directory := filepath.Join(parent, "installation")
	if _, err := Create(directory, parent, 8443, got); err != nil {
		t.Fatal(err)
	}
	if err := os.Remove(marker); err != nil {
		t.Fatal(err)
	}
	releaseImage = "registry.example/new@sha256:" + strings.Repeat("c", 64)
	got, err = CheckPrerequisites(context.Background(), directory)
	if err != nil || got != image {
		t.Fatalf("restart did not restore its original image: %s %v", got, err)
	}
	data, err := os.ReadFile(log)
	if err != nil || strings.Count(string(data), "pull "+image) != 2 {
		t.Fatalf("expected the exact digest to be pulled twice: %s %v", data, err)
	}
	releaseImage = "registry.example/tessera:latest"
	if _, err := CheckPrerequisites(context.Background(), ""); err == nil {
		t.Fatal("release accepted a mutable image tag")
	}
	releaseImage = ""
	if _, err := CheckPrerequisites(context.Background(), ""); err == nil {
		t.Fatal("release accepted a missing image reference")
	}
}

func TestResumeRequiresMatchingWorkspaceAndCompleteFiles(t *testing.T) {
	parent := t.TempDir()
	workspace := filepath.Join(parent, "workspace")
	if err := os.Mkdir(workspace, 0o700); err != nil {
		t.Fatal(err)
	}
	directory := filepath.Join(parent, "installation")
	if _, err := Create(directory, workspace, 8443, "sha256:"+strings.Repeat("a", 64)); err != nil {
		t.Fatal(err)
	}
	ok, port, err := Resume(directory, workspace)
	if err != nil || !ok || port != 8443 {
		t.Fatalf("valid resume not recognized: %v %d %v", ok, port, err)
	}
	t.Chdir(parent)
	if ok, _, err := Resume("installation", "workspace"); err != nil || !ok {
		t.Fatalf("relative setup paths were not recognized: %v", err)
	}
	if _, _, err := Resume(directory, parent); err == nil {
		t.Fatal("different workspace accepted")
	}
	if err := os.Remove(filepath.Join(directory, "compose.yaml")); err != nil {
		t.Fatal(err)
	}
	if _, _, err := Resume(directory, workspace); err == nil {
		t.Fatal("incomplete installation accepted")
	}
}

func TestStartRejectsInvalidInputsBeforeDocker(t *testing.T) {
	for _, tc := range []struct {
		username string
		password string
		port     int
	}{
		{"", "valid long password", 8443},
		{"owner", "short", 8443},
		{"owner", "valid long password", 0},
		{"owner", "valid long\npassword", 8443},
	} {
		if err := Start(context.Background(), t.TempDir(), tc.username, tc.password, tc.port); err == nil {
			t.Fatal("invalid startup input was accepted")
		}
	}
}

func TestStartStopsWhenMigrationFails(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("test uses a shell executable")
	}
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "compose.yaml"), compose, 0o600); err != nil {
		t.Fatal(err)
	}
	log := filepath.Join(dir, "docker.log")
	script := "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$TEST_DOCKER_LOG\"\ncase \"$*\" in *'run --rm --no-deps -T migrate'*) exit 1;; esac\n"
	if err := os.WriteFile(filepath.Join(dir, "docker"), []byte(script), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", dir+string(os.PathListSeparator)+os.Getenv("PATH"))
	t.Setenv("TEST_DOCKER_LOG", log)
	err := Start(context.Background(), dir, "owner", "valid long password", 8443)
	if err == nil || !strings.Contains(err.Error(), "database migration") {
		t.Fatalf("expected migration failure, got %v", err)
	}
	data, err := os.ReadFile(log)
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(data), "bootstrap-owner") || strings.Contains(string(data), "local-authenticated") || strings.Contains(string(data), "valid long password") {
		t.Fatalf("startup continued or exposed a password: %s", data)
	}
}

func TestPinnedLocalCARejectsReplacement(t *testing.T) {
	dir := t.TempDir()
	original := []byte("original CA")
	if err := pinLocalCA(dir, original); err != nil {
		t.Fatal(err)
	}
	if err := pinLocalCA(dir, original); err != nil {
		t.Fatalf("resume with same CA: %v", err)
	}
	if err := pinLocalCA(dir, []byte("unexpected CA")); err == nil {
		t.Fatal("accepted a different CA")
	}
	saved, err := os.ReadFile(filepath.Join(dir, localCAFile))
	if err != nil || string(saved) != string(original) {
		t.Fatalf("the original CA was not preserved: %v", err)
	}
}
