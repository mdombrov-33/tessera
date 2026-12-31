package setup

import (
	"os"
	"path/filepath"
	"testing"
)

func TestChangedEntryRequiresFreshReview(t *testing.T) {
	root := t.TempDir()
	path := filepath.Join(root, "main.py")
	if err := os.WriteFile(path, []byte("run()\n"), 0600); err != nil {
		t.Fatal(err)
	}
	d := Discover(root)
	plan := Plan{Python: true, PythonEntry: "main.py"}
	if _, err := d.Review(plan); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte("new_run()\n"), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := d.Approve(plan); err == nil {
		t.Fatal("accepted changed source")
	}
}
