// Package terminal presents the application setup decisions and returns the reviewed plan.
package terminal

import (
	"errors"
	"os"
	"strings"

	"charm.land/bubbles/v2/textinput"
	tea "charm.land/bubbletea/v2"
	"github.com/charmbracelet/x/term"
	"github.com/mdombrov-33/tessera/cli/internal/api"
	"github.com/mdombrov-33/tessera/cli/internal/setup"
	"github.com/spf13/cobra"
)

type stage int

const (
	languages stage = iota
	python
	agents
	script
	project
	name
	environment
	capture
	review
	cancel
	path
)

type option struct {
	label, detail string
	action        func()
	edit          stage
}

type Wizard struct {
	discovery          *setup.Discovery
	projects           []api.AccessibleProjectResponse
	plan               setup.Plan
	current            stage
	editing, approved  bool
	focus, scroll      int
	input              textinput.Model
	issue              string
	title, description string
	choices            []option
	details            []string
	previous           setup.Plan
	parent             stage
	history            []stage
	confirmed          map[stage]bool
	width, height      int
	light, color       bool
}

func Choose(cmd *cobra.Command, d *setup.Discovery, projects []api.AccessibleProjectResponse) (setup.Plan, bool, error) {
	in, inputFile := cmd.InOrStdin().(*os.File)
	out, outputFile := cmd.OutOrStdout().(*os.File)
	if !inputFile || !outputFile || !term.IsTerminal(in.Fd()) || !term.IsTerminal(out.Fd()) {
		return setup.Plan{}, false, errors.New("interactive setup needs a terminal. Use tessera init --yes for scripted setup")
	}
	w := New(d, projects)
	program := tea.NewProgram(w, tea.WithInput(in), tea.WithOutput(out), tea.WithContext(cmd.Context()))
	if _, err := program.Run(); err != nil {
		return setup.Plan{}, false, err
	}
	return w.plan, w.approved, nil
}

func New(d *setup.Discovery, projects []api.AccessibleProjectResponse) *Wizard {
	w := &Wizard{discovery: d, projects: projects, width: 80, height: 24, color: os.Getenv("NO_COLOR") == "" && os.Getenv("TERM") != "dumb"}
	w.plan = d.Initial
	if w.plan.Name == "" {
		w.plan.Name = d.Name
	}
	w.plan.Python, w.plan.TypeScript = d.Python, d.TypeScript
	w.plan.Bun, w.plan.Agents = !w.plan.Manual && d.Bun, !w.plan.Manual && d.AgentsEvidence != ""
	w.input = textinput.New()
	w.input.Prompt = "> "
	w.input.CharLimit = 4096
	w.input.SetWidth(w.taskWidth() - 4)
	w.confirmed = map[stage]bool{}
	w.show(languages)
	return w
}

func (w *Wizard) Result() (setup.Plan, bool) { return w.plan, w.approved }

func (w *Wizard) Init() tea.Cmd {
	if w.color {
		return tea.RequestBackgroundColor
	}
	return nil
}

func (w *Wizard) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch key := msg.(type) {
	case tea.WindowSizeMsg:
		w.width, w.height = key.Width, key.Height
		w.input.SetWidth(max(1, w.taskWidth()-4))
		w.scroll = -1
	case tea.BackgroundColorMsg:
		w.light = !key.IsDark()
	case tea.KeyPressMsg:
		keyName := key.Keystroke()
		switch keyName {
		case "ctrl+c":
			return w, tea.Quit
		case "esc":
			if w.current == languages && !w.editing {
				return w, tea.Quit
			}
			w.back()
		case "enter":
			if w.scroll >= 0 {
				f := w.layout()
				if f.focus < w.scroll || f.focus >= w.scroll+f.rows {
					w.scroll = -1
					return w, nil
				}
			}
			return w, w.confirm()
		case "pgup", "pgdown":
			w.page(keyName == "pgdown")
		default:
			if w.current == name || w.current == path {
				w.issue = ""
				w.input, _ = w.input.Update(msg)
				w.scroll = -1
			} else if keyName == "space" && w.current == languages {
				w.toggle()
			} else if keyName == "up" || keyName == "down" {
				delta := 1
				if keyName == "up" {
					delta = -1
				}
				n := len(w.choices)
				w.focus = (w.focus + delta + n) % n
				w.scroll = -1
			}
		}
	case tea.PasteMsg:
		if w.current == name || w.current == path {
			w.input, _ = w.input.Update(msg)
			w.scroll = -1
		}
	}
	return w, nil
}

func (w *Wizard) toggle() {
	if w.focus == 0 {
		w.plan.Python = !w.plan.Python
	} else {
		w.plan.TypeScript = !w.plan.TypeScript
	}
	w.issue = ""
}

func (w *Wizard) back() {
	if w.current == path {
		w.show(w.parent)
		return
	}
	if w.editing {
		w.plan = w.previous
		w.editing = false
		w.show(review)
		return
	}
	last := len(w.history) - 1
	w.show(w.history[last])
	w.history = w.history[:last]
}

func (w *Wizard) confirm() tea.Cmd {
	if w.current != review {
		w.issue = ""
	}
	switch w.current {
	case languages:
		if !w.plan.Python && !w.plan.TypeScript {
			w.issue = "Select a language with Space."
			return nil
		}
		if !w.plan.Manual && w.plan.Python && !w.confirmed[python] {
			w.plan.Agents = w.discovery.AgentsEvidence != ""
		}
		if !w.plan.Manual && w.plan.TypeScript && !w.confirmed[script] {
			w.plan.Bun = w.discovery.Bun
		}
		if !w.plan.Python {
			w.plan.PythonEntry = ""
			w.plan.Agents = false
			delete(w.confirmed, python)
			delete(w.confirmed, agents)
		}
		if !w.plan.TypeScript {
			w.plan.TypeScriptEntry = ""
			w.plan.Bun = false
			delete(w.confirmed, script)
		}
	case name, path:
		value := w.input.Value()
		if strings.TrimSpace(value) == "" {
			w.issue = "Enter a value."
			return nil
		}
		if w.current == name {
			w.plan.Name = strings.TrimSpace(value)
		} else {
			trial := w.plan
			if w.parent == python {
				trial.PythonEntry = value
			} else {
				trial.TypeScriptEntry = value
				trial.Bun = false
			}
			if _, err := w.discovery.Review(trial); err != nil {
				w.issue = err.Error() + " Choose a different file or add the import yourself."
				return nil
			}
			w.plan = trial
			w.current = w.parent
		}
	case review:
		choice := w.choices[w.focus]
		if choice.edit == cancel {
			return tea.Quit
		}
		if choice.edit == review {
			if w.issue != "" {
				return nil
			}
			w.approved = true
			return tea.Quit
		}
		w.previous = w.plan
		w.editing = true
		w.show(choice.edit)
		return nil
	default:
		w.choices[w.focus].action()
		if w.current == path || w.issue != "" {
			return nil
		}
	}
	w.confirmed[w.current] = true
	if !w.editing {
		w.history = append(w.history, w.current)
	}
	for _, next := range w.steps() {
		if next > w.current && (!w.editing || !w.confirmed[next]) {
			w.show(next)
			return nil
		}
	}
	if w.editing {
		w.history = w.steps()
	}
	w.editing = false
	w.show(review)
	return nil
}

func (w *Wizard) steps() []stage {
	steps := []stage{languages}
	if !w.plan.Manual && w.plan.Python {
		steps = append(steps, python)
		if w.discovery.AgentsEvidence != "" {
			steps = append(steps, agents)
		}
	}
	if !w.plan.Manual && w.plan.TypeScript {
		steps = append(steps, script)
	}
	steps = append(steps, project)
	if w.plan.Project == "" {
		steps = append(steps, name)
	} else {
		steps = append(steps, environment)
	}
	return append(steps, capture)
}

func (w *Wizard) show(next stage) {
	w.current = next
	w.issue = ""
	w.focus, w.scroll = 0, -1
	w.choices, w.details = nil, nil
	w.input.Blur()
	d, p := w.discovery, &w.plan
	switch next {
	case languages:
		w.title = "Which processes should Tessera trace?"
		w.description = "Choose one or both. Automatic capture covers supported non-streaming text requests."
		w.choices = []option{
			{label: "Python", detail: "HTTPX  " + d.PythonEvidence},
			{label: "TypeScript / JavaScript", detail: "fetch  " + d.TypeScriptEvidence},
		}
		if !d.Python && !d.TypeScript {
			w.description = "No language detected. Choose one or both. Automatic capture covers supported non-streaming text requests."
		}
		if p.Manual {
			w.description = "Choose one or both for explicit instrumentation."
		}
	case python, script:
		w.entries()
	case agents:
		w.title = "OpenAI Agents"
		w.description = "Found openai-agents in " + d.AgentsEvidence
		w.choices = []option{
			{label: "Include workflows", detail: "Capture agents, tools and model calls.", action: func() { p.Agents = true }},
			{label: "Skip", action: func() { p.Agents = false }},
		}
		if !p.Agents {
			w.focus = 1
		}
	case project, environment:
		w.destinations()
	case name:
		w.title = "New project name"
		w.description = "Tessera will create the " + w.newEnvironment() + " environment."
		w.input.SetValue(p.Name)
		w.input.CursorEnd()
		w.input.Focus()
	case path:
		w.title = "Entry point"
		w.description = "Enter the source file path relative to the repository."
		if w.parent == python {
			w.input.SetValue(p.PythonEntry)
		} else {
			w.input.SetValue(p.TypeScriptEntry)
		}
		w.input.CursorEnd()
		w.input.Focus()
	case capture:
		w.title = "What should Tessera store?"
		w.description = "Use only approved development data."
		w.choices = []option{
			{label: "Metadata only", detail: "Timing and outcome without prompts or replies.", action: func() { p.Capture = false }},
			{label: "Include content", detail: "Also store prompts and replies.", action: func() { p.Capture = true }},
		}
		if p.Capture {
			w.focus = 1
		}
	case review:
		w.review()
	}
}

func (w *Wizard) entries() {
	d, p := w.discovery, &w.plan
	language, entries, selected := "Python", d.PythonEntries, p.PythonEntry
	if w.current == script {
		language, entries, selected = "TypeScript / JavaScript", d.TypeScriptEntries, p.TypeScriptEntry
		if d.Bun {
			w.choices = append(w.choices, option{label: "Bun preload", detail: "Create bunfig.toml", action: func() {
				p.Bun = true
				p.TypeScriptEntry = ""
			}})
		}
	}
	w.title = language + " entry point"
	w.description = "Select the file that starts your app."
	if len(entries) == 0 && len(w.choices) == 0 {
		w.description = "No entry point detected. Choose a file or add the import yourself."
	}
	for _, entry := range entries {
		w.choices = append(w.choices, option{label: entry.Path, detail: entry.Evidence, action: func() {
			trial := *p
			if w.current == python {
				trial.PythonEntry = entry.Path
			} else {
				trial.TypeScriptEntry = entry.Path
				trial.Bun = false
			}
			if _, err := d.Review(trial); err != nil {
				w.issue = err.Error() + " Choose a different file or add the import yourself."
				return
			}
			*p = trial
		}})
	}
	w.choices = append(w.choices, option{label: "Choose another file", action: func() {
		w.parent = w.current
		w.show(path)
	}},
		option{label: "Add the import myself", action: func() {
			if w.current == python {
				p.PythonEntry = ""
			} else {
				p.TypeScriptEntry = ""
				p.Bun = false
			}
		}})
	if selected != "" {
		w.focus = len(w.choices) - 2
		for i, item := range w.choices {
			if item.label == selected {
				w.focus = i
				break
			}
		}
	} else if w.confirmed[w.current] && (w.current == python || !p.Bun) {
		w.focus = len(w.choices) - 1
	} else if w.current == python || !d.Bun {
		if len(entries) != 1 {
			w.focus = len(w.choices) - 2
		}
		if len(entries) == 1 && entries[0].Evidence != "Common entry point" {
			w.description = entries[0].Path + " needs manual review. " + entries[0].Evidence
			w.focus = len(w.choices) - 1
		}
	}
}

func (w *Wizard) newEnvironment() string {
	if w.plan.Environment != "" {
		return w.plan.Environment
	}
	return "Development"
}

func (w *Wizard) destinations() {
	p := &w.plan
	if w.current == project {
		w.title = "Project"
		w.description = "Choose where this app sends traces."
		w.choices = append(w.choices, option{label: "New project", detail: p.Name + " / " + w.newEnvironment(), action: func() {
			if p.Project != "" {
				delete(w.confirmed, name)
			}
			if p.Project != "" {
				p.Environment = ""
			}
			p.Project = ""
		}})
		for _, item := range w.projects {
			if len(item.Environments) == 0 && p.Project != item.Id {
				continue
			}
			if p.Project == item.Id {
				w.focus = len(w.choices)
			}
			w.choices = append(w.choices, option{label: item.Name, detail: item.Id, action: func() {
				if p.Project != item.Id {
					p.Environment = ""
					delete(w.confirmed, environment)
				}
				p.Project = item.Id
			}})
		}
	} else {
		w.title = "Environment"
		w.description = "Choose an environment in this project."
		for _, item := range w.projects {
			if p.Project != item.Id {
				continue
			}
			if w.discovery.Initial.Environment != "" {
				requested := w.discovery.Initial.Environment
				found := false
				for _, env := range item.Environments {
					found = found || env.Id == requested
				}
				if !found {
					w.choices = append(w.choices, option{label: "New environment", detail: requested, action: func() { p.Environment = requested }})
				}
			}
			for _, env := range item.Environments {
				if p.Environment == env.Id {
					w.focus = len(w.choices)
				}
				w.choices = append(w.choices, option{label: env.Name, detail: env.Id, action: func() { p.Environment = env.Id }})
			}
		}
	}
}

func (w *Wizard) review() {
	w.title = "Review changes"
	w.description = "Select a row to edit it. Apply writes the changes below."
	files, err := w.discovery.Review(w.plan)
	if err != nil {
		w.issue = err.Error()
		w.description = "Edit a choice or cancel."
	}
	w.details = files
	for _, step := range w.steps() {
		label, value := w.summary(step)
		w.choices = append(w.choices, option{label: label, detail: value, edit: step})
	}
	w.focus = len(w.choices)
	if err == nil {
		w.choices = append(w.choices, option{label: "Apply", edit: review})
	} else {
		w.focus = 0
	}
	w.choices = append(w.choices, option{label: "Cancel", edit: cancel})
}

func (w *Wizard) summary(step stage) (string, string) {
	p := w.plan
	switch step {
	case languages:
		var selected []string
		if p.Python {
			selected = append(selected, "Python")
		}
		if p.TypeScript {
			selected = append(selected, "TypeScript")
		}
		return "Languages", strings.Join(selected, ", ")
	case python:
		if p.PythonEntry != "" {
			return "Python", p.PythonEntry
		}
		return "Python", "Manual import"
	case agents:
		if p.Agents {
			return "Agents", "Include"
		}
		return "Agents", "Skip"
	case script:
		if p.Bun {
			return "TypeScript", "Bun preload"
		}
		if p.TypeScriptEntry != "" {
			return "TypeScript", p.TypeScriptEntry
		}
		return "TypeScript", "Manual import"
	case project:
		for _, item := range w.projects {
			if item.Id == p.Project {
				return "Project", item.Name + "  " + item.Id
			}
		}
		return "Project", "New"
	case name:
		return "Name", p.Name + " / " + w.newEnvironment()
	case environment:
		for _, item := range w.projects {
			for _, env := range item.Environments {
				if env.Id == p.Environment {
					return "Environment", env.Name + "  " + env.Id
				}
			}
		}
		return "Environment", p.Environment
	case capture:
		if p.Capture {
			return "Capture", "Include content"
		}
		return "Capture", "Metadata only"
	}
	return "", ""
}
