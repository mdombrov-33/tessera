package terminal

import (
	"strings"
	"unicode"

	tea "charm.land/bubbletea/v2"
	"charm.land/lipgloss/v2"
	"github.com/charmbracelet/x/ansi"
)

type styles struct {
	title, quiet, selection lipgloss.Style
}

func (w *Wizard) styles() styles {
	if !w.color {
		return styles{}
	}
	muted, accent, tint := "#bdb9ad", "#d5eb79", "#343a25"
	if w.light {
		muted, accent, tint = "#605f55", "#465400", "#e8edcc"
	}
	return styles{
		title:     lipgloss.NewStyle().Bold(true),
		quiet:     lipgloss.NewStyle().Foreground(lipgloss.Color(muted)),
		selection: lipgloss.NewStyle().Bold(true).Foreground(lipgloss.Color(accent)).Background(lipgloss.Color(tint)),
	}
}

func safe(value string) string {
	return strings.Map(func(r rune) rune {
		if unicode.IsControl(r) || unicode.Is(unicode.Cf, r) {
			return '�'
		}
		return r
	}, value)
}

func wrap(value string, width int) []string {
	return strings.Split(ansi.Wrap(value, max(width, 1), "/"), "\n")
}

func (w *Wizard) taskWidth() int {
	if w.width < 76 {
		return max(1, w.width-2)
	}
	return w.width - w.width/3 - 4
}

func (w *Wizard) context() []string {
	d := w.discovery
	lines := []string{"Repository", safe(d.Root), "", "Project files", safe(d.Workspace), "", "Private installation", safe(d.Installation)}
	if d.Origin != "" {
		lines = append(lines, "", safe(d.Origin))
	}
	return lines
}

func (w *Wizard) sidebar(width int, s styles) []string {
	var lines []string
	for _, line := range w.context() {
		for _, part := range wrap(line, width) {
			lines = append(lines, s.quiet.Render(part))
		}
	}
	for _, step := range w.steps() {
		if !w.confirmed[step] || w.current == review {
			continue
		}
		label, value := w.summary(step)
		lines = append(lines, "", s.title.Render(label))
		lines = append(lines, wrap(safe(value), width)...)
	}
	return lines
}

func (w *Wizard) task(width int, s styles) ([]string, int) {
	lines := wrap(s.title.Render(w.title), width)
	lines = append(lines, wrap(s.quiet.Render(safe(w.description)), width)...)
	lines = append(lines, "")
	if w.issue != "" {
		lines = append(lines, wrap(s.title.Render(safe(w.issue)), width)...)
	}
	if w.current == name || w.current == path {
		input := w.input.View()
		if !w.color {
			input = ansi.Strip(input)
		}
		return append(lines, ansi.Truncate(input, width, "")), len(lines)
	}
	focus := 0
	for i, choice := range w.choices {
		if w.current == review && choice.edit == review {
			lines = append(lines, "", s.title.Render("Changes"))
			for _, file := range w.details {
				lines = append(lines, wrap(safe(file), width)...)
			}
			lines = append(lines, "")
		}
		label := safe(choice.label)
		if w.current == review && choice.detail != "" {
			label += strings.Repeat(" ", max(2, 14-ansi.StringWidth(label))) + safe(choice.detail)
		}
		if w.current == languages {
			mark := "[ ] "
			if i == 0 && w.plan.Python || i == 1 && w.plan.TypeScript {
				mark = "[x] "
			}
			label = mark + label
		}
		prefix := "  "
		style := lipgloss.NewStyle()
		if i == w.focus {
			prefix = "> "
			style = s.selection
			focus = len(lines)
		}
		for j, line := range wrap(label, width-2) {
			if j > 0 {
				prefix = "  "
			}
			lines = append(lines, style.Render(prefix+line))
		}
		if choice.detail != "" && w.current != review {
			for _, line := range wrap(safe(choice.detail), width-4) {
				lines = append(lines, "    "+s.quiet.Render(line))
			}
		}
	}
	return lines, focus
}

type frame struct {
	header, body, footer, sidebar []string
	focus, rows, left             int
}

func (w *Wizard) layout() frame {
	s := w.styles()
	width := max(1, w.width-2)
	heading := "Tessera  /  Connect application"
	if w.color {
		heading = "▞  " + heading
	}
	rule := s.quiet.Render(strings.Repeat("─", width))
	f := frame{header: []string{s.title.Render(ansi.Truncate(heading, width, "")), rule}}
	task, focus := w.task(w.taskWidth(), s)
	if w.width >= 76 {
		f.left = w.width / 3
		f.sidebar = w.sidebar(f.left-2, s)
		f.body = task
		f.focus = focus
	} else {
		if w.current == languages || w.current == review {
			for _, line := range w.context() {
				for _, part := range wrap(line, width) {
					f.body = append(f.body, s.quiet.Render(part))
				}
			}
		} else {
			var choices []string
			for _, step := range w.steps() {
				if w.confirmed[step] {
					_, value := w.summary(step)
					choices = append(choices, safe(value))
				}
			}
			f.body = append(f.body, wrap(s.quiet.Render(strings.Join(choices, "  /  ")), width)...)
		}
		f.focus = len(f.body) + 1 + focus
		f.body = append(f.body, "")
		f.body = append(f.body, task...)
	}
	keys := "↑↓ Move   Enter Confirm   Esc Back"
	if w.current == languages {
		keys = "↑↓ Move   Space Toggle   Enter Continue   Esc Cancel"
	}
	if w.current == name || w.current == path {
		keys = "Enter Confirm   Esc Back"
	}
	if w.current == review {
		keys = "↑↓ Move   Enter Select   Esc Back"
	}
	if w.editing {
		keys = strings.Replace(keys, "Esc Cancel", "Esc Back", 1)
	}
	f.footer = append([]string{rule}, wrap(s.quiet.Render(keys), width)...)
	if len(f.body) > w.height-len(f.header)-len(f.footer) {
		f.footer = append(f.footer, wrap(s.quiet.Render("PgUp / PgDn  Scroll"), width)...)
	}
	if w.height > 0 && len(f.header)+len(f.footer) >= w.height {
		f.header = f.header[:min(len(f.header), max(0, w.height-2))]
		f.footer = f.footer[:min(len(f.footer), max(0, w.height-len(f.header)-1))]
	}
	f.rows = max(1, w.height-len(f.header)-len(f.footer))
	if len(f.sidebar) > f.rows && w.current != review {
		var choices []string
		for _, step := range w.steps() {
			if w.confirmed[step] {
				label, value := w.summary(step)
				choices = append(choices, wrap(label+"  "+safe(value), f.left-2)...)
			}
		}
		if len(choices) > 0 {
			choices = choices[max(0, len(choices)-f.rows):]
			f.sidebar = append(f.sidebar[:f.rows-len(choices)], choices...)
		}
	}
	return f
}

func (f frame) start(scroll int) int {
	if scroll < 0 {
		scroll = max(0, f.focus-f.rows+min(f.rows, 3))
	}
	return min(scroll, max(0, len(f.body)-f.rows))
}

func (w *Wizard) page(down bool) {
	f := w.layout()
	delta := max(1, f.rows-1)
	if !down {
		delta = -delta
	}
	w.scroll = f.start(max(0, f.start(w.scroll)+delta))
}

func (w *Wizard) View() tea.View {
	f := w.layout()
	start := f.start(w.scroll)
	lines := f.header
	for i := 0; i < f.rows && (start+i < len(f.body) || i < len(f.sidebar)); i++ {
		var line string
		if start+i < len(f.body) {
			line = f.body[start+i]
		}
		if f.left > 0 {
			var side string
			if i < len(f.sidebar) {
				side = f.sidebar[i]
			}
			line = side + strings.Repeat(" ", max(0, f.left-2-ansi.StringWidth(side))) + w.styles().quiet.Render(" │  ") + line
		}
		lines = append(lines, line)
	}
	lines = append(lines, f.footer...)
	for i, line := range lines {
		lines[i] = " " + line
	}
	view := tea.NewView(strings.Join(lines, "\n"))
	view.AltScreen = true
	return view
}
