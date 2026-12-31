package terminal_test

import (
	"bytes"
	"strings"
	"testing"

	tea "charm.land/bubbletea/v2"
	"github.com/charmbracelet/x/ansi"
	"github.com/mdombrov-33/tessera/cli/internal/api"
	"github.com/mdombrov-33/tessera/cli/internal/setup"
	"github.com/mdombrov-33/tessera/cli/internal/terminal"
	"github.com/spf13/cobra"
	"os"
	"path/filepath"
)

func press(model tea.Model, keys ...rune) {
	for _, key := range keys {
		model.Update(tea.KeyPressMsg{Code: key})
	}
}

func TestNoGuessAndCancel(t *testing.T) {
	d := &setup.Discovery{Root: t.TempDir(), Name: "orders"}
	w := terminal.New(d, nil)
	press(w, tea.KeyEnter)
	if !strings.Contains(ansi.Strip(w.View().Content), "Select a language") {
		t.Fatal(w.View().Content)
	}
	press(w, tea.KeyEscape)
	if _, ok := w.Result(); ok {
		t.Fatal("cancelled setup approved")
	}
}

func TestReviewEditCapture(t *testing.T) {
	d := &setup.Discovery{Root: t.TempDir(), Name: "orders", Python: true, PythonEvidence: "pyproject.toml"}
	w := terminal.New(d, nil)
	press(w, tea.KeyEnter, tea.KeyDown, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter)
	if view := ansi.Strip(w.View().Content); !strings.Contains(view, "Metadata only") || !strings.Contains(view, "Apply") {
		t.Fatal(view)
	}
	press(w, tea.KeyUp, tea.KeyEnter, tea.KeyDown, tea.KeyEnter, tea.KeyEnter)
	plan, ok := w.Result()
	if !ok || !plan.Capture || !plan.Python || plan.PythonEntry != "" || plan.Name != "orders" {
		t.Fatalf("approved %v plan %+v", ok, plan)
	}
}

func TestNarrowMixedReview(t *testing.T) {
	t.Setenv("NO_COLOR", "1")
	d := &setup.Discovery{Root: t.TempDir(), Name: "orders", Python: true, TypeScript: true, Installation: "/tmp/" + strings.Repeat("very-long-directory/", 6)}
	w := terminal.New(d, nil)
	press(w, tea.KeyEnter, tea.KeyDown, tea.KeyEnter, tea.KeyDown, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter)
	w.Update(tea.WindowSizeMsg{Width: 48, Height: 18})
	content := w.View().Content
	if !strings.Contains(content, "> Apply") || strings.Contains(content, "\x1b") {
		t.Fatal(content)
	}
	checkSize := func() {
		t.Helper()
		lines := strings.Split(w.View().Content, "\n")
		if len(lines) > 18 {
			t.Fatal(lines)
		}
		for _, line := range lines {
			if ansi.StringWidth(line) > 48 {
				t.Fatal(line)
			}
		}
	}
	checkSize()
	press(w, tea.KeyPgUp)
	checkSize()
	press(w, tea.KeyEnter)
	if _, ok := w.Result(); ok {
		t.Fatal("approved a hidden action")
	}
	if !strings.Contains(w.View().Content, "> Apply") {
		t.Fatal(w.View().Content)
	}
	press(w, tea.KeyDown, tea.KeyEnter)
	if _, ok := w.Result(); ok {
		t.Fatal("cancelled setup approved")
	}
}

func TestManualPathAndDuplicateProjects(t *testing.T) {
	root := t.TempDir()
	if err := os.WriteFile(filepath.Join(root, "worker.py"), []byte("run()\n"), 0600); err != nil {
		t.Fatal(err)
	}
	d := setup.Discover(root)
	projects := []api.AccessibleProjectResponse{
		{Name: "Orders", Id: "a", Environments: []api.AccessibleEnvironmentResponse{{Id: "first", Name: "Dev"}}},
		{Name: "Orders", Id: "b", Environments: []api.AccessibleEnvironmentResponse{{Id: "second", Name: "Dev"}}},
	}
	w := terminal.New(d, projects)
	press(w, tea.KeySpace, tea.KeyEnter, tea.KeyEnter)
	w.Update(tea.PasteMsg{Content: "../worker.py"})
	press(w, tea.KeyEnter)
	if !strings.Contains(ansi.Strip(w.View().Content), "relative path") {
		t.Fatal(w.View().Content)
	}
	press(w, tea.KeyEscape, tea.KeyEnter)
	w.Update(tea.PasteMsg{Content: "worker.py"})
	press(w, tea.KeyEnter, tea.KeyDown, tea.KeyDown, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter)
	p, ok := w.Result()
	if !ok || p.PythonEntry != "worker.py" || p.Project != "b" || p.Environment != "second" {
		t.Fatalf("approved %v plan %+v", ok, p)
	}
}

func TestRedirectedSetupFailsWithoutPrompt(t *testing.T) {
	cmd := &cobra.Command{}
	var out bytes.Buffer
	cmd.SetOut(&out)
	cmd.SetIn(strings.NewReader(""))
	if _, ok, err := terminal.Choose(cmd, &setup.Discovery{}, nil); err == nil || ok || out.Len() != 0 {
		t.Fatalf("approved %v err %v output %q", ok, err, out.String())
	}
}

func TestShortViewportKeepsFocusAndSidebar(t *testing.T) {
	d := &setup.Discovery{Root: t.TempDir(), Name: "orders", Python: true}
	w := terminal.New(d, nil)
	press(w, tea.KeyEnter, tea.KeyDown, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter)
	w.Update(tea.WindowSizeMsg{Width: 80, Height: 7})
	view := ansi.Strip(w.View().Content)
	if !strings.Contains(view, "> Apply") || !strings.Contains(view, "Repository") {
		t.Fatal(view)
	}
}

func TestFlaggedSetupKeepsChoicesWithoutGuessing(t *testing.T) {
	d := setup.Discover(t.TempDir())
	d.Initial = setup.Plan{Name: "orders", Environment: "Sandbox", Capture: true, Manual: true}
	w := terminal.New(d, nil)
	press(w, tea.KeyEnter)
	if !strings.Contains(ansi.Strip(w.View().Content), "Select a language") {
		t.Fatal(w.View().Content)
	}
	press(w, tea.KeySpace, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter, tea.KeyEnter)
	view := ansi.Strip(w.View().Content)
	if !strings.Contains(view, "Sandbox") || !strings.Contains(view, "Include content") {
		t.Fatal(view)
	}
	press(w, tea.KeyEnter)
	p, ok := w.Result()
	if !ok || !p.Python || p.TypeScript || !p.Manual || p.Name != "orders" || p.Environment != "Sandbox" || !p.Capture {
		t.Fatalf("approved %v plan %+v", ok, p)
	}
}
