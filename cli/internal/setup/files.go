package setup

import (
	"bytes"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

type File struct {
	Path string
	Data []byte
}

type Files []File

func (f File) exists() (bool, error) {
	info, err := os.Lstat(f.Path)
	if errors.Is(err, os.ErrNotExist) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	if info.Mode().IsRegular() && info.Size() == int64(len(f.Data)) {
		data, err := os.ReadFile(f.Path)
		if err == nil && bytes.Equal(data, f.Data) {
			return true, nil
		}
	}
	return false, fmt.Errorf("existing %s differs from the generated connection", filepath.Base(f.Path))
}

func (f File) write() error {
	if exists, err := f.exists(); exists || err != nil {
		return err
	}
	temp, err := os.CreateTemp(filepath.Dir(f.Path), ".tessera-*")
	if err != nil {
		return err
	}
	defer os.Remove(temp.Name())
	_, err = temp.Write(f.Data)
	if err = errors.Join(err, temp.Close()); err != nil {
		return err
	}
	return os.Link(temp.Name(), f.Path)
}

func (p Plan) Validate(root string) error {
	for _, item := range []struct{ entry, hash string }{{p.PythonEntry, p.PythonHash}, {p.TypeScriptEntry, p.TypeScriptHash}} {
		if item.entry == "" {
			continue
		}
		raw, err := source(root, item.entry, strings.HasSuffix(item.entry, ".py"))
		if err != nil {
			return err
		}
		offset, line, err := insertion(raw, item.entry, p.workspaceName())
		if err != nil {
			return err
		}
		if !bytes.HasPrefix(raw[offset:], []byte(line)) && digest(raw) != item.hash {
			return fmt.Errorf("%s changed after review. Inspect it and run tessera init for a fresh review", item.entry)
		}
	}
	return nil
}

func (files Files) Check(root string, p Plan) error {
	if err := p.Validate(root); err != nil {
		return err
	}
	for _, file := range files {
		if _, err := file.exists(); err != nil {
			return err
		}
	}
	return nil
}

func (files Files) Apply(root string, p Plan) error {
	if err := files.Check(root, p); err != nil {
		return err
	}
	for _, file := range files {
		if err := file.write(); err != nil {
			return err
		}
	}
	if err := applyImport(root, p.PythonEntry, p.PythonHash, p.workspaceName()); err != nil {
		return err
	}
	return applyImport(root, p.TypeScriptEntry, p.TypeScriptHash, p.workspaceName())
}
