package workspace

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestCreateWorkspace(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "tessera")
	got, err := Create(dir)
	if err != nil {
		t.Fatal(err)
	}
	if got != dir {
		t.Fatalf("workspace path = %q, want %q", got, dir)
	}
	for _, name := range []string{"README.md", ".gitignore"} {
		if _, err := os.Stat(filepath.Join(dir, name)); err != nil {
			t.Errorf("missing %s: %v", name, err)
		}
	}
	if _, err := os.Stat(filepath.Join(dir, "evals")); !os.IsNotExist(err) {
		t.Fatalf("unneeded evals directory must not be created: %v", err)
	}
	readme, err := os.ReadFile(filepath.Join(dir, "README.md"))
	if err != nil || !strings.Contains(string(readme), "browser access") || !strings.Contains(string(readme), "still in development") {
		t.Fatal("workspace must explain that browser access is still in development")
	}
}

func TestCreateWorkspaceNeverOverwritesExistingDirectory(t *testing.T) {
	dir := t.TempDir()
	original := filepath.Join(dir, "README.md")
	if err := os.WriteFile(original, []byte("keep me"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, err := Create(dir); err == nil {
		t.Fatal("expected an existing directory to be refused")
	}
	data, err := os.ReadFile(original)
	if err != nil || string(data) != "keep me" {
		t.Fatalf("existing file changed: %q, %v", data, err)
	}
}
