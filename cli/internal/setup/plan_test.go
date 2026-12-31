package setup

import (
	"os"
	"path/filepath"
	"strings"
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

func TestResumeAfterPartialWrite(t *testing.T) {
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
	approved, err := d.Approve(plan)
	if err != nil {
		t.Fatal(err)
	}
	files := Files{{filepath.Join(root, "one"), []byte("saved")}, {filepath.Join(root, "two"), []byte("pending")}}
	if err := os.WriteFile(files[0].Path, files[0].Data, 0600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte("changed"), 0600); err != nil {
		t.Fatal(err)
	}
	if err := files.Apply(root, approved); err == nil {
		t.Fatal("overwrote the concurrent edit")
	}
	if _, err := os.Stat(files[1].Path); !os.IsNotExist(err) {
		t.Fatal("wrote a file despite conflict")
	}
	if err := os.WriteFile(path, []byte("run()\n"), 0600); err != nil {
		t.Fatal(err)
	}
	for range 2 {
		if err := files.Apply(root, approved); err != nil {
			t.Fatal(err)
		}
	}
	data, err := os.ReadFile(path)
	if err != nil || string(data) != "import tessera.trace\nrun()\n" {
		t.Fatal("expected exactly one import")
	}
}

func TestSpacedFutureImportRequiresManualPlacement(t *testing.T) {
	root := t.TempDir()
	if err := os.WriteFile(filepath.Join(root, "main.py"), []byte("from  __future__\timport annotations\n"), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := Discover(root).Review(Plan{Python: true, PythonEntry: "main.py"}); err == nil {
		t.Fatal("would insert an import before a future statement")
	}
}

func TestCustomWorkspaceReviewAndNestedImport(t *testing.T) {
	root := t.TempDir()
	if err := os.Mkdir(filepath.Join(root, "src"), 0700); err != nil {
		t.Fatal(err)
	}
	entry := filepath.Join(root, "src", "index.ts")
	if err := os.WriteFile(entry, []byte("run()\n"), 0600); err != nil {
		t.Fatal(err)
	}
	d := Discover(root)
	d.Workspace = filepath.Join(root, "instrumentation")
	plan := Plan{TypeScript: true, TypeScriptEntry: "src/index.ts"}
	files, err := d.Review(plan)
	if err != nil || !strings.Contains(strings.Join(files, "\n"), `import "../instrumentation/trace.mjs";`) {
		t.Fatalf("review %v error %v", files, err)
	}
	approved, err := d.Approve(plan)
	if err != nil {
		t.Fatal(err)
	}
	if err := (Files{}).Apply(root, approved); err != nil {
		t.Fatal(err)
	}
	data, err := os.ReadFile(entry)
	if err != nil || string(data) != "import \"../instrumentation/trace.mjs\";\nrun()\n" {
		t.Fatalf("entry %s error %v", data, err)
	}
}
