package commands

import (
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestEntryEditPreservesChangesAndIsIdempotent(t *testing.T) {
	root := t.TempDir()
	name := "main.py"
	path := filepath.Join(root, name)
	original := []byte("#!/usr/bin/env python3\r\nprint('same app')\r\n")
	if err := os.WriteFile(path, original, 0700); err != nil {
		t.Fatal(err)
	}
	digest := fmt.Sprintf("%x", sha256.Sum256(original))
	if err := applyImport(root, name, digest); err != nil {
		t.Fatal(err)
	}
	if err := applyImport(root, name, digest); err != nil {
		t.Fatal(err)
	}
	actual, err := os.ReadFile(path)
	if err != nil || string(actual) != "#!/usr/bin/env python3\r\nimport tessera.trace\r\nprint('same app')\r\n" {
		t.Fatal("unexpected entry point")
	}
	if err := os.WriteFile(path, []byte("changed"), 0700); err != nil {
		t.Fatal(err)
	}
	if err := applyImport(root, name, digest); err == nil {
		t.Fatal("overwrote a concurrent edit")
	}
}

func TestMixedDiscoveryDoesNotExecuteApp(t *testing.T) {
	root := t.TempDir()
	for _, name := range []string{"main.py", "index.ts"} {
		if err := os.WriteFile(filepath.Join(root, name), []byte("untrusted source"), 0600); err != nil {
			t.Fatal(err)
		}
	}
	plan, err := chooseIntegrations(nil, root, appOptions{yes: true})
	if err != nil || !plan.Python || !plan.TypeScript || plan.TypeScriptEntry != "" || plan.PythonEntry != "" {
		t.Fatal("unexpected mixed plan")
	}
}

func TestStartupFailurePreservesApprovedConnection(t *testing.T) {
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	repo := filepath.Join(root, "repo")
	if err := os.Mkdir(repo, 0700); err != nil {
		t.Fatal(err)
	}
	t.Chdir(repo)
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	installation := filepath.Join(root, "private")
	args := []string{"init", "--yes", "--installation-dir", installation, "--project", "sample", "--capture-content"}
	check := func(context.Context, string) (string, error) { return "sha256:" + strings.Repeat("a", 64), nil }
	start := func(context.Context, string, string, string, int, bool) error { return errors.New("stopped") }
	record := privateFile(installation, filepath.Join(repo, "tessera"))
	var original []byte
	for attempt := range 2 {
		cmd := newRoot(check, start)
		cmd.SetArgs(args)
		if err := cmd.Execute(); err == nil || !strings.Contains(err.Error(), "startup stopped") {
			t.Fatalf("unexpected result %v", err)
		}
		raw, err := os.ReadFile(record)
		if err != nil {
			t.Fatal(err)
		}
		if attempt == 0 {
			original = raw
		} else if string(raw) != string(original) {
			t.Fatal("retry replaced the approved connection")
		}
	}
}

func TestInterruptedReceiptUsesNewestAcceptedTrace(t *testing.T) {
	c := connection{Installation: t.TempDir(), Workspace: "app"}
	file := privateFile(c.Installation, c.Workspace)
	if err := os.Mkdir(filepath.Dir(file), 0700); err != nil {
		t.Fatal(err)
	}
	for suffix, id := range map[string]string{".accepted": "new", ".receipt": "old"} {
		if err := os.WriteFile(file+suffix, []byte(`{"state":"accepted","id":"`+id+`"}`), 0600); err != nil {
			t.Fatal(err)
		}
	}
	if state, latest, err := c.delivery(); err != nil || state != "accepted" || latest != "new" {
		t.Fatalf("state %s latest %s error %v", state, latest, err)
	}
}

func TestInterruptedWorkspaceScaffoldResumes(t *testing.T) {
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	repo := filepath.Join(root, "repo")
	if err := os.Mkdir(repo, 0700); err != nil {
		t.Fatal(err)
	}
	t.Chdir(repo)
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	installation := filepath.Join(root, "private")
	args := []string{"init", "--yes", "--installation-dir", installation}
	check := func(context.Context, string) (string, error) { return "sha256:" + strings.Repeat("a", 64), nil }
	start := func(context.Context, string, string, string, int, bool) error { return errors.New("stopped") }
	for attempt := range 2 {
		cmd := newRoot(check, start)
		cmd.SetArgs(args)
		if err := cmd.Execute(); err == nil || !strings.Contains(err.Error(), "startup stopped") {
			t.Fatalf("unexpected result %v", err)
		}
		if attempt == 0 {
			if err := os.Remove("tessera/.gitignore"); err != nil {
				t.Fatal(err)
			}
		}
	}
	if _, err := os.Stat("tessera/.gitignore"); err != nil {
		t.Fatal(err)
	}
}

func TestCreationConflictStopsBeforeStartup(t *testing.T) {
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	repo := filepath.Join(root, "repo")
	if err := os.Mkdir(repo, 0700); err != nil {
		t.Fatal(err)
	}
	t.Chdir(repo)
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	if err := os.WriteFile("bun.lock", nil, 0600); err != nil {
		t.Fatal(err)
	}
	check := func(context.Context, string) (string, error) {
		return "sha256:" + strings.Repeat("a", 64), os.WriteFile("bunfig.toml", []byte("user configuration"), 0600)
	}
	start := func(context.Context, string, string, string, int, bool) error {
		t.Fatal("started despite an unreviewed bunfig.toml")
		return nil
	}
	cmd := newRoot(check, start)
	cmd.SetArgs([]string{"init", "--yes", "--installation-dir", filepath.Join(root, "private")})
	if err := cmd.Execute(); err == nil || !strings.Contains(err.Error(), "bunfig.toml") {
		t.Fatalf("unexpected result %v", err)
	}
}
