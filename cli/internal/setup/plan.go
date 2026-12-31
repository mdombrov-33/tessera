// Package setup inspects an application and prepares its connection without running it.
package setup

type Discovery struct {
	Root, Workspace, Installation, Origin, Name        string
	Fresh, Bun, Python, TypeScript                     bool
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
