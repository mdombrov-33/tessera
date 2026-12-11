package installation

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestUpRequiresCompletedInit(t *testing.T) {
	parent := t.TempDir()
	path := filepath.Join(parent, "installation")

	if _, err := Up(context.Background(), path); err == nil || !strings.Contains(err.Error(), "no installation here") {
		t.Fatalf("missing installation did not point to init: %v", err)
	}
	if _, err := Create(path, parent, 8443, "sha256:"+strings.Repeat("a", 64)); err != nil {
		t.Fatal(err)
	}

	t.Setenv("PATH", t.TempDir())
	if _, err := Up(context.Background(), path); err == nil || !strings.Contains(err.Error(), "saved local CA is unavailable") {
		t.Fatalf("partial installation did not point to init: %v", err)
	}
	if _, err := os.Stat(filepath.Join(path, localCAFile)); !os.IsNotExist(err) {
		t.Fatalf("up wrote a CA during incomplete setup: %v", err)
	}
}
