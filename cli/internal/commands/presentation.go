package commands

import (
	"fmt"
	"github.com/charmbracelet/x/ansi"
	"io"
	"os"
	"strings"
	"unicode"

	"github.com/charmbracelet/x/term"
)

func terminal(out io.Writer) (int, bool) {
	f, ok := out.(*os.File)
	if !ok || !term.IsTerminal(f.Fd()) {
		return 0, false
	}
	w, _, _ := term.GetSize(f.Fd())
	return w, true
}

func styled(out io.Writer) bool {
	_, tty := terminal(out)
	return tty && os.Getenv("NO_COLOR") == "" && os.Getenv("TERM") != "dumb"
}

func heading(out io.Writer, title string) {
	if styled(out) {
		fmt.Fprintf(out, "\033[1m▞  Tessera\033[0m  /  %s\n", title)
		return
	}
	fmt.Fprintf(out, "Tessera / %s\n", title)
}

func field(out io.Writer, label, value string) {
	width, tty := terminal(out)
	if !tty || width <= 0 {
		fmt.Fprintf(out, "%-16s%s\n", label, value)
		return
	}
	value = strings.Map(func(r rune) rune {
		if unicode.IsControl(r) {
			return '�'
		}
		return r
	}, value)
	indent := 16
	if width < 54 {
		fmt.Fprintln(out, label)
		indent = 2
		label = ""
	}
	text := ansi.Wrap(value, max(1, width-indent-1), "/")
	fmt.Fprintf(out, "%-*s%s\n", indent, label, strings.ReplaceAll(text, "\n", "\n"+strings.Repeat(" ", indent)))
}

func step(out io.Writer, index int, task string) {
	names := []string{"Location", "Owner", "Review"}
	fmt.Fprintln(out)
	if styled(out) {
		fmt.Fprintf(out, "\033[1m%s\033[0m\n", names[index-1])
	} else {
		fmt.Fprintln(out, names[index-1])
	}
	fmt.Fprintln(out, task)
}

func quote(path string) string {
	return "'" + strings.ReplaceAll(path, "'", "'\\''") + "'"
}

func retrySetup(workspace, private string) string {
	return "tessera init --dir " + quote(workspace) + " --installation-dir " + quote(private)
}
