package installation

import (
	"context"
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
		if _, err := Create(path, parent, 8443); err != nil {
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

func TestResumeRequiresMatchingWorkspaceAndCompleteFiles(t *testing.T) {
	parent := t.TempDir()
	workspace := filepath.Join(parent, "workspace")
	if err := os.Mkdir(workspace, 0o700); err != nil {
		t.Fatal(err)
	}
	directory := filepath.Join(parent, "installation")
	if _, err := Create(directory, workspace, 8443); err != nil {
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
