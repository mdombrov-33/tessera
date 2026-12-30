// Command tessera launches the standalone personal CLI for this module version.
package main

import (
	"fmt"
	"os"
	"runtime/debug"
	"strings"
)

// Release builds outside the Go module proxy supply their tag with -ldflags.
var version string

func main() {
	if version == "" {
		if info, ok := debug.ReadBuildInfo(); ok {
			version = info.Main.Version
		}
	}
	args := os.Args[1:]
	if len(args) == 0 || len(args) == 1 && (args[0] == "help" || args[0] == "--help" || args[0] == "-h") {
		fmt.Println(`Usage: tessera <command> [flags]

Run tessera init inside your application to set up the personal workbench.
Use up, status, doctor, open and down to manage the installation.
Use run or disconnect to manage application capture.

The first command downloads and verifies the matching standalone executable.
Run tessera <command> --help for detailed options or tessera --version for the release.`)
		return
	}
	if len(args) == 1 && (args[0] == "--version" || args[0] == "-v" || args[0] == "version") {
		fmt.Println("tessera version", strings.TrimPrefix(version, "v"))
		return
	}
	path, err := provision(version)
	if err == nil {
		err = handoff(path)
	}
	fmt.Fprintln(os.Stderr, "tessera:", err)
	os.Exit(1)
}
