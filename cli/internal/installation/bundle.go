package installation

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"strings"
)

var embeddedRuntime []byte
var embeddedDigest string

func bundleDigest() string {
	if len(embeddedRuntime) == 0 {
		return ""
	}
	return embeddedDigest
}

func runtimeDirectory(directory string, saved manifest) (string, error) {
	if len(embeddedRuntime) == 0 && saved.Bundle == "" && NativeBuild() {
		return nativeBundle, nil
	}
	if !NativeBuild() || saved.Bundle != embeddedDigest || fmt.Sprintf("%x", sha256.Sum256(embeddedRuntime)) != embeddedDigest {
		return "", errors.New("restore the matching Tessera executable before starting this installation")
	}
	archive, err := zip.NewReader(bytes.NewReader(embeddedRuntime), int64(len(embeddedRuntime)))
	if err != nil {
		return "", err
	}
	target := filepath.Join(directory, "runtime-"+embeddedDigest)
	if _, err := os.Lstat(target); errors.Is(err, os.ErrNotExist) {
		stage, err := os.MkdirTemp(directory, ".runtime-")
		if err != nil {
			return "", err
		}
		defer os.RemoveAll(stage)
		if err := unpackRuntime(archive, stage); err != nil {
			return "", err
		}
		if err := os.Rename(stage, target); err != nil {
			return "", err
		}
	} else if err != nil {
		return "", err
	}
	if err := verifyRuntime(archive, target); err != nil {
		return "", fmt.Errorf("cannot verify installed runtime: %w", err)
	}
	return target, nil
}

func unpackRuntime(archive *zip.Reader, stage string) error {
	root, err := os.OpenRoot(stage)
	if err != nil {
		return err
	}
	defer root.Close()
	for _, entry := range archive.File {
		if !entry.Mode().IsRegular() || !filepath.IsLocal(entry.Name) || strings.Contains(entry.Name, "\\") {
			return errors.New("unsafe runtime entry")
		}
		if err := root.MkdirAll(filepath.Dir(entry.Name), 0700); err != nil {
			return err
		}
		source, err := entry.Open()
		if err != nil {
			return err
		}
		file, err := root.OpenFile(entry.Name, os.O_WRONLY|os.O_EXCL|os.O_CREATE, entry.Mode().Perm()&0700)
		if err != nil {
			source.Close()
			return err
		}
		_, err = io.Copy(file, source)
		if err := errors.Join(err, file.Close(), source.Close()); err != nil {
			return err
		}
	}
	return nil
}

func verifyRuntime(archive *zip.Reader, directory string) error {
	expected := make(map[string]*zip.File, len(archive.File))
	for _, entry := range archive.File {
		expected[entry.Name] = entry
	}
	err := filepath.WalkDir(directory, func(path string, file os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		info, err := file.Info()
		if err != nil {
			return err
		}
		if runtime.GOOS != "windows" && info.Mode().Perm()&0077 != 0 {
			return errors.New("runtime files must be private")
		}
		if file.IsDir() {
			return nil
		}
		name, err := filepath.Rel(directory, path)
		if err != nil {
			return err
		}
		name = filepath.ToSlash(name)
		entry := expected[name]
		if entry == nil || !info.Mode().IsRegular() || runtime.GOOS != "windows" && info.Mode().Perm() != entry.Mode().Perm()&0700 {
			return fmt.Errorf("unexpected runtime file: %s", name)
		}
		source, err := entry.Open()
		if err != nil {
			return err
		}
		defer source.Close()
		actual, err := os.Open(path)
		if err != nil {
			return err
		}
		defer actual.Close()
		want, got := sha256.New(), sha256.New()
		if _, err := io.Copy(want, source); err != nil {
			return err
		}
		if _, err := io.Copy(got, actual); err != nil {
			return err
		}
		if !bytes.Equal(want.Sum(nil), got.Sum(nil)) {
			return fmt.Errorf("runtime file changed: %s", name)
		}
		delete(expected, name)
		return nil
	})
	if err == nil && len(expected) != 0 {
		return errors.New("runtime files missing")
	}
	return err
}
