package commands

import (
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"

	"charm.land/huh/v2"
	"github.com/spf13/cobra"
)

type integrationPlan struct {
	Agents          bool   `json:"python_agents,omitempty"`
	Manual          bool   `json:"manual,omitempty"`
	Python          bool   `json:"python,omitempty"`
	TypeScript      bool   `json:"typescript,omitempty"`
	PythonEntry     string `json:"python_entry,omitempty"`
	TypeScriptEntry string `json:"typescript_entry,omitempty"`
	PythonHash      string `json:"python_hash,omitempty"`
	TypeScriptHash  string `json:"typescript_hash,omitempty"`
	Bun             bool   `json:"bun,omitempty"`
}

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

func languageHints(root string) (bool, bool) {
	python := filePresent(root, "pyproject.toml") || filePresent(root, "requirements.txt") ||
		filePresent(root, "app.py") || filePresent(root, "main.py")
	typescript := filePresent(root, "package.json") || filePresent(root, "tsconfig.json") ||
		filePresent(root, "index.ts") || supportsBun(root)
	return python, typescript
}

var pythonEntries = []string{"main.py", "app.py", "server.py"}
var scriptEntries = []string{"index.ts", "main.ts", "app.ts", "server.ts", "src/index.ts", "src/main.ts", "src/server.ts", "index.mjs", "app.mjs", "index.js", "app.js"}

func chooseIntegrations(cmd *cobra.Command, root string, opts appOptions) (integrationPlan, error) {
	plan := integrationPlan{Manual: opts.manual}
	python, typescript := languageHints(root)
	if !python && !typescript {
		typescript = true
	}
	languages := []string{}
	if python {
		languages = append(languages, "Python")
	}
	if typescript {
		languages = append(languages, "TypeScript")
	}
	if !opts.yes {
		field := huh.NewMultiSelect[string]().Title("Which languages does this app use?").
			Description("Space toggles a language. Enter continues.").
			Options(huh.NewOption("Python", "Python"), huh.NewOption("TypeScript / JavaScript", "TypeScript")).
			Value(&languages).Validate(func(values []string) error {
			if len(values) == 0 {
				return errors.New("Select at least one language")
			}
			return nil
		})
		if err := runSetupPrompt(cmd, field); err != nil {
			return plan, err
		}
	}
	plan.Python = slices.Contains(languages, "Python")
	plan.TypeScript = slices.Contains(languages, "TypeScript")
	if opts.manual {
		return plan, nil
	}
	if plan.Python {
		agents, err := chooseAgents(cmd, root, opts.yes)
		if err != nil {
			return plan, err
		}
		plan.Agents = agents
		entry, hash, err := chooseEntry(cmd, root, "Python", pythonEntries, opts.yes)
		if err != nil {
			return plan, err
		}
		plan.PythonEntry, plan.PythonHash = entry, hash
	}
	if plan.TypeScript {
		plan.Bun = supportsBun(root)
		if !plan.Bun {
			entry, hash, err := chooseEntry(cmd, root, "TypeScript", scriptEntries, opts.yes)
			if err != nil {
				return plan, err
			}
			plan.TypeScriptEntry, plan.TypeScriptHash = entry, hash
		}
	}
	return plan, nil
}

func chooseAgents(cmd *cobra.Command, root string, quiet bool) (bool, error) {
	for _, name := range []string{"pyproject.toml", "requirements.txt"} {
		source, err := getSource(root, name)
		if err != nil || !strings.Contains(strings.ToLower(string(source)), "openai-agents") {
			continue
		}
		if quiet {
			return true, nil
		}
		enabled := true
		err = runSetupPrompt(cmd, huh.NewConfirm().Title("Capture OpenAI Agents workflows?").
			Description("Found openai-agents in "+name+". Include agents, tools and model calls.").
			Affirmative("Include").Negative("Skip").Value(&enabled))
		return enabled, err
	}
	return false, nil
}

func chooseEntry(cmd *cobra.Command, root, language string, names []string, quiet bool) (string, string, error) {
	var candidates []huh.Option[string]
	for _, name := range names {
		if filepath.Dir(name) == "src" {
			info, err := os.Lstat(filepath.Join(root, "src"))
			if err != nil || !info.IsDir() {
				continue
			}
		}
		if !filePresent(root, name) {
			continue
		}
		data, err := getSource(root, name)
		if err != nil || strings.Contains(string(data), "tessera") {
			continue
		}
		if language == "Python" && (strings.Contains(string(data), "from __future__ import") || strings.HasPrefix(strings.TrimSpace(string(data)), `"""`)) {
			continue
		}
		if strings.HasSuffix(name, ".js") {
			var manifest struct {
				Type string `json:"type"`
			}
			raw, err := getSource(root, "package.json")
			if err != nil || json.Unmarshal(raw, &manifest) != nil || manifest.Type != "module" {
				continue
			}
		}
		candidates = append(candidates, huh.NewOption(name, name))
	}
	if len(candidates) == 0 || quiet {
		return "", "", nil
	}
	var entry string
	if len(candidates) == 1 {
		entry = candidates[0].Value
	}
	candidates = append(candidates, huh.NewOption("Add the import myself", ""))
	desc := "Trace OpenAI, OpenRouter and Anthropic text calls through fetch."
	if language == "Python" {
		desc = "Trace OpenAI, OpenRouter and Anthropic text calls through HTTPX."
	}
	if err := runSetupPrompt(cmd, huh.NewSelect[string]().Title(language+" · Where does the app start?").
		Description(desc).Options(candidates...).Value(&entry)); err != nil {
		return "", "", err
	}
	if entry == "" {
		return "", "", nil
	}
	data, err := getSource(root, entry)
	if err != nil {
		return "", "", err
	}
	return entry, fmt.Sprintf("%x", sha256.Sum256(data)), nil
}

func importLine(entry string) string {
	if strings.HasSuffix(entry, ".py") {
		return "import tessera.trace"
	}
	path := "./tessera/trace.mjs"
	if filepath.Dir(entry) == "src" {
		path = "../tessera/trace.mjs"
	}
	return "import \"" + path + "\";"
}

func (plan integrationPlan) review(cmd *cobra.Command) {
	out := cmd.OutOrStdout()
	field(out, "Files", "tessera/connection.json, README.md, .gitignore and .local.json")
	field(out, "Credentials", "Private to this installation")
	if plan.Python {
		field(out, "Python", "tessera/trace.py · HTTPX")
		if plan.Agents {
			field(out, "OpenAI Agents", "Register a tracing processor alongside existing processors")
		}
		if plan.PythonEntry == "" {
			field(out, "Manual import", "import tessera.trace")
		}
	}
	if plan.TypeScript {
		field(out, "TypeScript", "tessera/trace.mjs and trace.d.mts · fetch")
		if plan.Bun {
			field(out, "Bun", "Create bunfig.toml with the Tessera preload")
		} else if plan.TypeScriptEntry == "" {
			field(out, "Manual import", importLine("index.ts"))
		}
	}
	for _, entry := range []string{plan.PythonEntry, plan.TypeScriptEntry} {
		if entry != "" {
			field(out, entry, "Add "+importLine(entry))
		}
	}
}

func applyImport(root, entry, digest string) error {
	if entry == "" {
		return nil
	}
	if !slices.Contains(slices.Concat(pythonEntries, scriptEntries), entry) {
		return errors.New("unrecognized entry point")
	}
	source, err := getSource(root, entry)
	if err != nil {
		return err
	}
	original := string(source)
	offset := 0
	if strings.HasPrefix(original, "#!") {
		offset = strings.IndexByte(original, '\n') + 1
		if offset == 0 {
			return errors.New("entry point contains only a shebang")
		}
	}
	line := importLine(entry) + "\n"
	if strings.Contains(original, "\r\n") {
		line = importLine(entry) + "\r\n"
	}
	if strings.HasPrefix(original[offset:], line) {
		return nil
	}
	if fmt.Sprintf("%x", sha256.Sum256(source)) != digest {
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
	return os.Rename(temp.Name(), path)
}
