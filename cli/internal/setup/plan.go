// Package setup inspects an application and prepares its connection without running it.
package setup

import (
	"bytes"
	"errors"
	"fmt"
	"path/filepath"
)

type Discovery struct {
	reviewed                                           *Plan
	Root, Workspace, Installation, Origin, Name        string
	Fresh, Standalone, Bun, Python, TypeScript         bool
	PythonEvidence, TypeScriptEvidence, AgentsEvidence string
	PythonEntries, TypeScriptEntries                   []Candidate
}

type Candidate struct {
	Path, Evidence string
}

type Plan struct {
	Agents                     bool   `json:"python_agents,omitempty"`
	Manual                     bool   `json:"manual,omitempty"`
	Python                     bool   `json:"python,omitempty"`
	TypeScript                 bool   `json:"typescript,omitempty"`
	PythonEntry                string `json:"python_entry,omitempty"`
	TypeScriptEntry            string `json:"typescript_entry,omitempty"`
	PythonHash                 string `json:"python_hash,omitempty"`
	TypeScriptHash             string `json:"typescript_hash,omitempty"`
	Bun                        bool   `json:"bun,omitempty"`
	Name, Project, Environment string `json:"-"`
	Capture                    bool   `json:"-"`
}

// Review snapshots the selected sources. Approve only accepts the exact reviewed choices.
func (d *Discovery) Review(p Plan) ([]string, error) {
	d.reviewed = nil
	if p.Agents && !p.Python || p.PythonEntry != "" && !p.Python || p.TypeScriptEntry != "" && !p.TypeScript || p.Bun && (!p.TypeScript || p.TypeScriptEntry != "") {
		return nil, errors.New("Choose one integration per selected language")
	}
	workspace := filepath.Base(d.Workspace)
	files := []string{"Create " + workspace + "/README.md, .gitignore, .local.json and connection.json"}
	if d.Fresh {
		if d.Standalone {
			files = append(files, "Private installation  installation.json, server.key, local-ca.crt and runtime")
		} else {
			files = append(files, "Private installation  installation.json, compose.yaml, Caddyfile, .env and .gitignore")
		}
	}
	if d.Installation != "" {
		files = append(files, "Private connection  credentials in connections/")
	}
	if p.Python {
		files = append(files, "Create "+workspace+"/trace.py")
		if p.PythonEntry == "" {
			files = append(files, "Manual import  Add import tessera.trace before provider imports")
		}
	}
	if p.TypeScript {
		files = append(files, "Create "+workspace+"/trace.mjs and trace.d.mts")
		if p.Bun {
			if !supportsBun(d.Root) {
				return nil, errors.New("Bun preload is unavailable. Check the lockfile and existing bunfig.toml")
			}
			files = append(files, `Create bunfig.toml with preload = ["./tessera/trace.mjs"]`)
		} else if p.TypeScriptEntry == "" {
			files = append(files, "Manual import  Add "+importLine("index.ts")+" before provider imports")
		}
	}
	for _, item := range []struct {
		entry  string
		python bool
		hash   *string
	}{{p.PythonEntry, true, &p.PythonHash}, {p.TypeScriptEntry, false, &p.TypeScriptHash}} {
		if item.entry == "" {
			continue
		}
		data, err := source(d.Root, item.entry, item.python)
		if err != nil {
			return nil, err
		}
		offset, line, err := insertion(data, item.entry)
		if err != nil {
			return nil, err
		}
		*item.hash = digest(data)
		if bytes.HasPrefix(data[offset:], []byte(line)) {
			files = append(files, item.entry+" already imports Tessera")
			continue
		}
		files = append(files, fmt.Sprintf("%s  Insert %s at line %d", item.entry, importLine(item.entry), 1+bytes.Count(data[:offset], []byte("\n"))))
	}
	d.reviewed = &p
	return files, nil
}

func (d *Discovery) Approve(p Plan) (Plan, error) {
	if d.reviewed == nil {
		return Plan{}, errors.New("Review the files before connecting")
	}
	approved := *d.reviewed
	if _, err := d.Review(p); err != nil {
		return Plan{}, err
	}
	if approved != *d.reviewed {
		return Plan{}, errors.New("Files changed after review. Run tessera init to review the changes")
	}
	return approved, nil
}

// Scripted keeps the original --yes defaults, including manual entry imports.
func Scripted(root string, manual bool) Plan {
	d := Discover(root)
	return Plan{Python: d.Python, TypeScript: d.TypeScript || !d.Python, Manual: manual,
		Agents: !manual && d.AgentsEvidence != "", Bun: !manual && d.Bun}
}
