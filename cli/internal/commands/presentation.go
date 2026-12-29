package commands

import (
	"fmt"
	"io"
	"os"
	"strings"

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
		fmt.Fprintf(out, "\033[32m▞\033[0m \033[1mTessera\033[0m  /  %s\n", title)
		return
	}
	fmt.Fprintf(out, "Tessera / %s\n", title)
}

func field(out io.Writer, label, value string) {
	width, _ := terminal(out)
	if width > 0 && width < 54 {
		fmt.Fprintf(out, "%s\n  %s\n", label, value)
		return
	}
	fmt.Fprintf(out, "%-16s%s\n", label, value)
}

func step(out io.Writer, index int, task string) {
	names := []string{"Location", "Owner", "Review"}
	width, _ := terminal(out)
	fmt.Fprintln(out)
	if width < 84 {
		fmt.Fprintf(out, "[%d/3] %s\n%s\n", index, names[index-1], task)
		return
	}
	for i, name := range names {
		marker := "  "
		if i+1 < index {
			marker = "ok"
		} else if i+1 == index {
			marker = " >"
		}
		text := ""
		if i+1 == index {
			text = task
		}
		fmt.Fprintf(out, "%s  %-12s  %s\n", marker, name, text)
	}
}

func quote(path string) string {
	return "'" + strings.ReplaceAll(path, "'", "'\\''") + "'"
}

func retrySetup(workspace, private string) string {
	return "tessera init --dir " + quote(workspace) + " --installation-dir " + quote(private)
}
