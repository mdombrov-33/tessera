package commands

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

// ErrNotReady is a nonzero outcome with a result already written to stdout.
var ErrNotReady = errors.New("installation checks did not establish readiness")

func installationDirectory() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", fmt.Errorf("locate home directory: %w", err)
	}
	return filepath.Join(home, ".tessera"), nil
}

func inspectionCommand(diagnostics bool) *cobra.Command {
	name, description := "status", "Check whether the local workbench is ready"
	if diagnostics {
		name, description = "doctor", "Diagnose local installation and Docker problems"
	}
	var directory string
	var jsonOutput bool
	cmd := &cobra.Command{
		Use: name, Short: description, Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			if directory == "" {
				var err error
				directory, err = installationDirectory()
				if err != nil {
					return err
				}
			}
			path, err := filepath.Abs(directory)
			if err != nil {
				return fmt.Errorf("resolve installation directory: %w", err)
			}
			if resolved, err := filepath.EvalSymlinks(path); err == nil {
				path = resolved
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), 25*time.Second)
			defer cancel()
			report := installation.Inspect(ctx, path, diagnostics)
			if diagnostics {
				return writeDoctor(cmd, report, jsonOutput)
			}
			return writeStatus(cmd, report.Status, jsonOutput)
		},
	}
	cmd.Flags().StringVar(&directory, "installation-dir", "", "installation directory (default: ~/.tessera)")
	cmd.Flags().BoolVar(&jsonOutput, "json", false, "write a JSON result")
	return cmd
}

func writeStatus(cmd *cobra.Command, status installation.Status, jsonOutput bool) error {
	out := cmd.OutOrStdout()
	if jsonOutput {
		if err := json.NewEncoder(out).Encode(status); err != nil {
			return err
		}
	} else {
		fmt.Fprintf(out, "Tessera / Installation status\n\nInstallation  %s\nState         %s\n", status.Installation, status.State)
		if status.Workspace != "" {
			fmt.Fprintf(out, "Workspace     %s\n", status.Workspace)
		}
		if status.WorkbenchURL != "" {
			fmt.Fprintf(out, "Workbench     %s\nApplication   %s\nPostgreSQL    %s\nHTTPS proxy   %s\nMigration     %s\n",
				status.WorkbenchURL, status.Application, status.Database, status.Proxy, status.Migration)
		}
		fmt.Fprintf(out, "\n%s\n", status.Detail)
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
		fmt.Fprintf(out, "Tessera / Installation diagnostics\n\nInstallation  %s\n\n", report.Status.Installation)
		for _, check := range report.Checks {
			fmt.Fprintf(out, "%s  %s\n  %s\n", check.Result, check.Name, check.Detail)
		}
	}
	if !passed {
		return ErrNotReady
	}
	return nil
}
