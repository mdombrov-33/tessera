// Package launcher provisions and starts the pinned Tessera runtime.
package launcher

import (
	"fmt"
	"log/slog"
	"os"
	"path/filepath"
	"runtime/debug"
)

// Run handles process arguments and exits on failure.
func Run() {
	args := os.Args[1:]
	if commandHelp(args) {
		return
	}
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
		launcherVersion := "(devel)"
		if info, ok := debug.ReadBuildInfo(); ok && info.Main.Version != "" {
			launcherVersion = info.Main.Version
		}
		fmt.Printf("tessera launcher %s (runtime %s)\n", launcherVersion, runtimeVersion)
		return
	}
	path, err := provision(diagnostics())
	if err == nil {
		err = launch(path)
	}
	fmt.Fprintln(os.Stderr, "tessera:", err)
	os.Exit(1)
}

func commandHelp(args []string) bool {
	if len(args) < 2 {
		return false
	}
	name := args[0]
	if name == "help" {
		name = args[1]
	} else {
		found := false
		for _, arg := range args[1:] {
			if arg == "--" {
				break
			}
			if arg == "--help" || arg == "-h" {
				found = true
				break
			}
		}
		if !found {
			return false
		}
	}
	usage, ok := map[string]string{
		"init": `[flags]
Connect the current application to a personal workbench.
  --project NAME        Project name or ID
  --environment NAME    Environment name or ID
  --capture-content     Include approved model inputs and outputs
  --manual              Use explicit instrumentation only
  --port PORT           Local HTTPS port
  --installation-dir PATH
  -y, --yes             Skip interactive prompts
  --dir PATH            Create a workspace (legacy Compose setup)
  --reset-owner-password  Reset a local Compose owner password`,
		"status":     "[--json] [--installation-dir PATH]\nShow installation status.",
		"doctor":     "[--json] [--installation-dir PATH]\nDiagnose installation problems.",
		"up":         "[--installation-dir PATH]\nStart an existing installation.",
		"open":       "[--print]\nOpen this application's latest trace or print its link.",
		"down":       "\nStop the personal workbench.",
		"run":        "-- <node|bun> [arguments...]\nRun with JavaScript model-call capture.",
		"disconnect": "\nRevoke the application's ingestion credential.",
	}[name]
	if ok {
		fmt.Printf("Usage: tessera %s %s\n", name, usage)
	}
	return ok
}

// Keep the user-wide setup lock until the standalone process exits. The
// download lock alone ends before setup can inspect or write the workspace.
func launch(path string) error {
	if os.Args[1] == "init" {
		cache, err := os.UserCacheDir()
		if err != nil {
			return err
		}
		lock, err := lockRelease(filepath.Join(cache, "tessera", "standalone", "init.lock"))
		if err != nil {
			return err
		}
		defer lock.Close()
		return initialize(path)
	}
	return handoff(path)
}

func diagnostics() *slog.Logger {
	var level slog.Level
	if value := os.Getenv("TESSERA_LOG_LEVEL"); value == "" || level.UnmarshalText([]byte(value)) != nil {
		return slog.New(slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: slog.LevelError + 1}))
	}
	opts := &slog.HandlerOptions{Level: level}
	if os.Getenv("TESSERA_LOG_FORMAT") == "json" {
		return slog.New(slog.NewJSONHandler(os.Stderr, opts))
	}
	return slog.New(slog.NewTextHandler(os.Stderr, opts))
}
