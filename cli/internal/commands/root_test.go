package commands

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestInitResumesAfterStartupFailure(t *testing.T) {
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	parent := t.TempDir()
	args := []string{"init", "--yes", "--dir", filepath.Join(parent, "workspace"), "--installation-dir", filepath.Join(parent, "installation"), "--port", "8444"}
	check := func(context.Context, string) (string, error) { return "sha256:" + strings.Repeat("a", 64), nil }
	first := newRoot(check, func(context.Context, string, string, string, int, bool) error { return errors.New("startup failed") })
	first.SetArgs(args)
	if err := first.Execute(); err == nil {
		t.Fatal("expected startup failure")
	}
	settings := filepath.Join(parent, "installation", ".env")
	before, err := os.ReadFile(settings)
	if err != nil {
		t.Fatal(err)
	}
	second := newRoot(check, func(_ context.Context, _ string, _, _ string, port int, _ bool) error {
		if port != 8444 {
			t.Fatalf("resume used port %d", port)
		}
		return nil
	})
	second.SetArgs(args)
	if err := second.Execute(); err != nil {
		t.Fatal(err)
	}
	after, err := os.ReadFile(settings)
	if err != nil || string(before) != string(after) {
		t.Fatal("resume replaced the original settings")
	}
}

func TestInitSupportsNonInteractiveCreation(t *testing.T) {
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	started := false
	root := newRoot(func(context.Context, string) (string, error) { return "sha256:" + strings.Repeat("a", 64), nil }, func(_ context.Context, _ string, username, password string, port int, _ bool) error {
		started = username == "owner" && password == "a test owner password" && port == 8443
		return nil
	})
	parent := t.TempDir()
	root.SetArgs([]string{"init", "--yes", "--dir", filepath.Join(parent, "workspace"), "--installation-dir", filepath.Join(parent, "installation")})
	if err := root.Execute(); err != nil {
		t.Fatal(err)
	}
	if !started {
		t.Fatal("installation was not started with the owner credentials")
	}
	for _, path := range []string{"workspace/README.md", "installation/.env", "installation/compose.yaml"} {
		if _, err := os.Stat(filepath.Join(parent, path)); err != nil {
			t.Fatalf("missing %s: %v", path, err)
		}
	}
}

func TestInitRejectsExistingInstallationBeforeCreatingWorkspace(t *testing.T) {
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	parent := t.TempDir()
	root := NewRoot()
	root.SetArgs([]string{"init", "--yes", "--dir", filepath.Join(parent, "workspace"), "--installation-dir", parent})
	if err := root.Execute(); err == nil {
		t.Fatal("expected conflict")
	}
	if _, err := os.Stat(filepath.Join(parent, "workspace")); !os.IsNotExist(err) {
		t.Fatal("workspace was created despite conflict")
	}
}
