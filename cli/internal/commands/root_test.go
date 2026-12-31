package commands

import (
	"bytes"
	"context"
	"encoding/json"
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

func TestOpenPrintForComposeScaffold(t *testing.T) {
	t.Setenv("TESSERA_OWNER_PASSWORD", "a test owner password")
	parent := t.TempDir()
	directory := filepath.Join(parent, "installation")
	root := newRoot(func(context.Context, string) (string, error) {
		return "sha256:" + strings.Repeat("a", 64), nil
	}, func(context.Context, string, string, string, int, bool) error { return nil })
	root.SetArgs([]string{"init", "--yes", "--dir", filepath.Join(parent, "workspace"), "--installation-dir", directory, "--port", "8444"})
	if err := root.Execute(); err != nil {
		t.Fatal(err)
	}

	open := NewRoot()
	var out bytes.Buffer
	open.SetOut(&out)
	open.SetArgs([]string{"open", "--installation-dir", directory, "--print"})
	if err := open.Execute(); err != nil {
		t.Fatal(err)
	}
	if out.String() != "https://localhost:8444\n" {
		t.Fatalf("unexpected link %q", out.String())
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

func TestCommandDiagnostics(t *testing.T) {
	var stderr bytes.Buffer
	t.Setenv("TESSERA_LOG_FORMAT", "json")
	for _, level := range []string{"", "DEBUG"} {
		t.Setenv("TESSERA_LOG_LEVEL", level)
		root := NewRoot()
		root.SetErr(&stderr)
		root.SetArgs([]string{"status", "--seeded-secret"})
		if err := Execute(root); err == nil {
			t.Fatal("expected invalid flag")
		}
		if level == "" && stderr.Len() != 0 {
			t.Fatalf("unexpected diagnostics: %s", stderr.String())
		}
	}
	var event map[string]any
	if err := json.Unmarshal(stderr.Bytes(), &event); err != nil || event["operation"] != "status" || event["outcome"] != "failure" || event["category"] == "" || event["time"] == nil || event["duration"] == nil || event["version"] == nil || strings.Contains(stderr.String(), "seeded-secret") {
		t.Fatalf("unsafe or incomplete diagnostic: %s", stderr.String())
	}
}
