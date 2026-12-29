package commands

import (
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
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
