package installation

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestBundleRefusesTamperingAndMismatchedVersion(t *testing.T) {
	if os.PathSeparator != '/' {
		t.Skip("standalone runtime requires Unix permissions")
	}
	previous, digest := embeddedRuntime, embeddedDigest
	t.Cleanup(func() { embeddedRuntime, embeddedDigest = previous, digest })
	var data bytes.Buffer
	archive := zip.NewWriter(&data)
	file, err := archive.Create("runtime/file")
	if err != nil {
		t.Fatal(err)
	}
	if _, err = file.Write([]byte("runtime")); err != nil {
		t.Fatal(err)
	}
	if err := archive.Close(); err != nil {
		t.Fatal(err)
	}
	embeddedRuntime = data.Bytes()
	embeddedDigest = fmt.Sprintf("%x", sha256.Sum256(embeddedRuntime))
	root := t.TempDir()
	saved := manifest{Native: true, Bundle: embeddedDigest}
	path, err := runtimeDirectory(root, saved)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := runtimeDirectory(root, manifest{Native: true, Bundle: "another"}); err == nil {
		t.Fatal("accepted the wrong bundle")
	}
	if err := os.WriteFile(filepath.Join(path, "runtime/file"), []byte("changed"), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := runtimeDirectory(root, saved); err == nil {
		t.Fatal("accepted modified runtime")
	}
}
