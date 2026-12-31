package commands

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

// ErrNotReady is a nonzero outcome with a result already written to stdout.
var ErrNotReady = errors.New("installation checks did not establish readiness")

func inspectionCommand(diagnostics bool) *cobra.Command {
	name, description := "status", "Check whether the local workbench is ready"
	if diagnostics {
		name, description = "doctor", "Diagnose the local installation and application connection"
	}
	var directory string
	var jsonOutput bool
	cmd := &cobra.Command{
		Use: name, Short: description, Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			path, err := resolveInstallationDirectory(directory)
			if err != nil {
				return err
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), 25*time.Second)
			defer cancel()
			report := installation.Inspect(ctx, path, diagnostics)
			if diagnostics {
				if installation.Standalone(path) {
					inspectConnection(ctx, &report)
				}
				return writeDoctor(cmd, report, jsonOutput)
			}
			return writeStatus(cmd, report.Status, jsonOutput)
		},
	}
	cmd.Flags().StringVar(&directory, "installation-dir", "", "installation directory (default: ~/.tessera)")
	cmd.Flags().BoolVar(&jsonOutput, "json", false, "write a JSON result")
	return cmd
}

func inspectConnection(ctx context.Context, report *installation.Inspection) {
	c, err := currentConnection()
	if err != nil || c.Installation != report.Status.Installation {
		return
	}
	add := func(name, result, detail string) {
		report.Checks = append(report.Checks, installation.Check{Name: name, Result: result, Detail: detail})
	}
	if report.Status.State != "ready" {
		add("connection", "unknown", "Start Tessera with tessera up and retry.")
	} else if err := c.verify(ctx); errors.Is(err, errWorkbench) {
		add("connection", "unknown", "Could not reach the workbench. Check tessera status and retry.")
	} else if err != nil {
		add("connection", "fail", "The credential or environment was rejected. Verify the project and reconnect.")
	} else {
		add("connection", "pass", c.Request.ProjectName+" / "+c.Request.EnvironmentName)
	}
	file := privateFile(c.Installation, c.Workspace)
	state, _, err := c.delivery()
	if err != nil {
		add("delivery", "fail", "Cannot read the last delivery status.")
		return
	}
	if state == "" {
		if _, err := os.Stat(file + ".loaded"); err == nil {
			add("delivery", "unknown", "Tracing loaded. No delivery attempt recorded. Make a supported request and check again.")
		} else {
			add("delivery", "unknown", "No delivery attempt recorded. Start your app and check the entry point.")
		}
		return
	}
	switch state {
	case "accepted":
		add("delivery", "pass", "Tessera received the last trace. Run tessera open to inspect it.")
	case "rejected":
		add("delivery", "fail", "Tessera rejected the last trace. Check capture permissions and payload size.")
	case "dropped":
		add("delivery", "fail", "Delivery failed. Make another request with Tessera running.")
	default:
		add("delivery", "fail", "Unknown delivery status.")
	}
}

func writeStatus(cmd *cobra.Command, status installation.Status, jsonOutput bool) error {
	out := cmd.OutOrStdout()
	if jsonOutput {
		if err := json.NewEncoder(out).Encode(status); err != nil {
			return err
		}
	} else {
		title := "Workbench · " + status.State
		switch status.State {
		case "ready":
			title = "Workbench ready"
		case "missing":
			title = "Installation not found"
		case "invalid":
			title = "Installation needs attention"
		case "unknown":
			title = "Workbench readiness unknown"
		}
		heading(out, title)
		if status.WorkbenchURL != "" {
			label := "Configured URL"
			if status.State == "ready" {
				label = "Open"
			}
			field(out, label, status.WorkbenchURL)
		}
		fmt.Fprintln(out)
		field(out, "Installation", status.Installation)
		if status.Workspace != "" {
			field(out, "Workspace", status.Workspace)
			if status.ComposeProject != "" {
				field(out, "Compose project", status.ComposeProject)
			}
		}
		if status.WorkbenchURL != "" {
			fmt.Fprintln(out)
			field(out, "Application", status.Application)
			field(out, "PostgreSQL", status.Database)
			field(out, "HTTPS proxy", status.Proxy)
			field(out, "Migration", status.Migration)
		}
		fmt.Fprintf(out, "\n%s\n", status.Detail)
		if status.State == "ready" {
			fmt.Fprintln(out, "Browser trust was not checked.")
		}
		if status.State == "stopped" {
			fmt.Fprintln(out, "Start with tessera up --installation-dir "+quote(status.Installation))
		}
	}
	if status.State != "ready" {
		return ErrNotReady
	}
	return nil
}

func writeDoctor(cmd *cobra.Command, report installation.Inspection, jsonOutput bool) error {
	out := cmd.OutOrStdout()
	passed := true
	for _, check := range report.Checks {
		if check.Result != "pass" {
			passed = false
		}
	}
	if jsonOutput {
		if err := json.NewEncoder(out).Encode(struct {
			Installation string               `json:"installation"`
			Passed       bool                 `json:"passed"`
			Checks       []installation.Check `json:"checks"`
		}{report.Status.Installation, passed, report.Checks}); err != nil {
			return err
		}
	} else {
		heading(out, "Installation diagnostics")
		field(out, "Installation", report.Status.Installation)
		labels := map[string]string{"docker_cli": "Docker CLI", "docker_daemon": "Docker daemon", "https_port": "HTTPS port", "application_image": "Application image"}
		for _, result := range []string{"fail", "unknown", "pass"} {
			for _, check := range report.Checks {
				if check.Result != result {
					continue
				}
				label := labels[check.Name]
				if label == "" {
					label = strings.ToUpper(check.Name[:1]) + check.Name[1:]
				}
				fmt.Fprintf(out, "\n%-9s%s\n", strings.ToUpper(result), label)
				if result != "pass" || check.Name == "services" || check.Name == "delivery" || check.Name == "connection" {
					fmt.Fprintf(out, "         %s\n", check.Detail)
				}
			}
		}
		if !passed {
			fmt.Fprintln(out, "\nRecheck with tessera doctor --installation-dir "+quote(report.Status.Installation))
		}
	}
	if !passed {
		return ErrNotReady
	}
	return nil
}
