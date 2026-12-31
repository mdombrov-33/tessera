package setup

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"unicode/utf8"
)

func filePresent(root, name string) bool {
	info, err := os.Lstat(filepath.Join(root, name))
	return err == nil && info.Mode().IsRegular()
}

func getSource(root, name string) ([]byte, error) {
	file, err := os.OpenRoot(root)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	info, err := file.Lstat(name)
	if err != nil || !info.Mode().IsRegular() || info.Size() > 1024*1024 {
		return nil, errors.New("expected a regular source file of at most 1 MB")
	}
	return file.ReadFile(name)
}

var pythonEntries = []string{"main.py", "app.py", "server.py"}
var scriptEntries = []string{"index.ts", "main.ts", "app.ts", "server.ts", "src/index.ts", "src/main.ts", "src/server.ts", "index.mjs", "app.mjs", "index.js", "app.js"}

func firstHint(root string, names ...string) string {
	for _, name := range names {
		if filePresent(root, name) {
			return name
		}
	}
	return ""
}

func supportsBun(root string) bool {
	_, err := os.Lstat(filepath.Join(root, "bunfig.toml"))
	return errors.Is(err, os.ErrNotExist) && firstHint(root, "bun.lock", "bun.lockb") != ""
}

func Discover(root string) *Discovery {
	d := &Discovery{Root: root, Name: filepath.Base(root), Workspace: filepath.Join(root, "tessera")}
	d.PythonEvidence = firstHint(root, "pyproject.toml", "requirements.txt")
	d.TypeScriptEvidence = firstHint(root, "tsconfig.json", "package.json")
	if supportsBun(root) {
		if lock := firstHint(root, "bun.lock", "bun.lockb"); lock != "" {
			d.Bun = true
			d.TypeScriptEvidence = lock
		}
	}
	for _, name := range []string{"pyproject.toml", "requirements.txt"} {
		raw, err := getSource(root, name)
		if err == nil && strings.Contains(strings.ToLower(string(raw)), "openai-agents") {
			d.AgentsEvidence = name
			break
		}
	}
	for _, name := range pythonEntries {
		if filePresent(root, name) {
			if d.PythonEvidence == "" {
				d.PythonEvidence = name
			}
			d.PythonEntries = append(d.PythonEntries, candidate(root, name, true))
		}
	}
	for _, name := range scriptEntries {
		if filePresent(root, name) {
			if d.TypeScriptEvidence == "" {
				d.TypeScriptEvidence = name
			}
			d.TypeScriptEntries = append(d.TypeScriptEntries, candidate(root, name, false))
		}
	}
	d.Python = d.PythonEvidence != ""
	d.TypeScript = d.TypeScriptEvidence != ""
	return d
}

func candidate(root, name string, python bool) Candidate {
	evidence := "Common entry point"
	raw, err := source(root, name, python)
	if err == nil {
		_, _, err = insertion(raw, name, "tessera")
	}
	if err != nil {
		evidence = err.Error()
	}
	return Candidate{name, evidence}
}

func source(root, name string, python bool) ([]byte, error) {
	if !filepath.IsLocal(name) || filepath.Clean(name) != name || strings.ContainsAny(name, "\"'\r\n\t\x1b") || !utf8.ValidString(name) {
		return nil, errors.New("Choose a relative path inside the repository")
	}
	if python && filepath.Ext(name) != ".py" || !python && filepath.Ext(name) != ".ts" && filepath.Ext(name) != ".mjs" && filepath.Ext(name) != ".js" {
		return nil, errors.New("Choose a .py file for Python or a .ts, .js or .mjs file for TypeScript")
	}
	for parent := filepath.Dir(name); parent != "."; parent = filepath.Dir(parent) {
		info, err := os.Lstat(filepath.Join(root, parent))
		if err != nil || !info.IsDir() {
			return nil, errors.New("Choose a directory without symbolic links")
		}
	}
	raw, err := getSource(root, name)
	if err != nil {
		return nil, err
	}
	if !utf8.Valid(raw) || strings.ContainsRune(string(raw), 0) {
		return nil, errors.New("Choose a UTF-8 text file")
	}
	if strings.HasSuffix(name, ".js") {
		var manifest struct {
			Type string `json:"type"`
		}
		pkg, err := getSource(root, "package.json")
		if err != nil || json.Unmarshal(pkg, &manifest) != nil || manifest.Type != "module" {
			return nil, errors.New("JavaScript needs package.json with type module")
		}
	}
	return raw, nil
}

func importLine(entry, workspace string) string {
	if strings.HasSuffix(entry, ".py") {
		return "import " + workspace + ".trace"
	}
	relative, _ := filepath.Rel(filepath.Dir(entry), filepath.Join(workspace, "trace.mjs"))
	path := filepath.ToSlash(relative)
	if !strings.HasPrefix(path, "../") {
		path = "./" + path
	}
	return "import " + strconv.Quote(path) + ";"
}

func insertion(raw []byte, entry, workspace string) (int, string, error) {
	original := string(raw)
	offset := 0
	if strings.HasPrefix(original, "#!") {
		offset = strings.IndexByte(original, '\n') + 1
		if offset == 0 {
			return 0, "", errors.New("Entry contains only a shebang")
		}
	}
	line := importLine(entry, workspace) + "\n"
	if strings.Contains(original, "\r\n") {
		line = importLine(entry, workspace) + "\r\n"
	}
	body := original[offset:]
	if strings.HasPrefix(body, line) {
		return offset, line, nil
	}
	if strings.Contains(body, "tessera") {
		return 0, "", errors.New("Existing Tessera reference needs manual review")
	}
	if strings.HasPrefix(body, "\ufeff") {
		return 0, "", errors.New("File begins with a byte order mark")
	}
	if strings.HasSuffix(entry, ".py") {
		if strings.Contains(body, "__future__") || strings.Contains(body, "coding:") || strings.Contains(body, "coding=") || strings.Contains(body, "\"\"\"") || strings.Contains(body, "'''") {
			return 0, "", errors.New("Python header or docstring requires manual placement")
		}
	} else if strings.Contains(body, "use strict") || strings.Contains(body, "use client") || strings.Contains(body, "use server") || strings.Contains(body, "/// <reference") {
		return 0, "", errors.New("JavaScript directive requires manual placement")
	}
	return offset, line, nil
}

func applyImport(root, entry, digest, workspace string) error {
	if entry == "" {
		return nil
	}

	raw, err := source(root, entry, strings.HasSuffix(entry, ".py"))
	if err != nil {
		return err
	}
	original := string(raw)
	offset, line, err := insertion(raw, entry, workspace)
	if err != nil {
		return err
	}
	if strings.HasPrefix(original[offset:], line) {
		return nil
	}
	if fmt.Sprintf("%x", sha256.Sum256(raw)) != digest {
		return errors.New("the entry point changed during setup; inspect it before retrying")
	}
	root, err = filepath.EvalSymlinks(root)
	if err != nil {
		return err
	}
	path := filepath.Join(root, entry)
	if parent, err := filepath.EvalSymlinks(filepath.Dir(path)); err != nil || parent != filepath.Dir(path) {
		return errors.New("unsafe source directory")
	}
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() {
		return errors.New("unsafe entry point")
	}
	temp, err := os.CreateTemp(filepath.Dir(path), ".tessera-")
	if err != nil {
		return err
	}
	defer os.Remove(temp.Name())
	_, err = temp.WriteString(original[:offset] + line + original[offset:])
	if err = errors.Join(err, temp.Chmod(info.Mode().Perm()), temp.Close()); err != nil {
		return err
	}
	current, err := source(root, entry, strings.HasSuffix(entry, ".py"))
	if err != nil || !bytes.Equal(raw, current) {
		return errors.New("Entry changed during setup. Run tessera init to review it again")
	}
	return os.Rename(temp.Name(), path)
}

func digest(data []byte) string { return fmt.Sprintf("%x", sha256.Sum256(data)) }
