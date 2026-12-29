package commands

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

func upCommand() *cobra.Command {
	var directory string
	cmd := &cobra.Command{
		Use:   "up",
		Short: "Start an existing local installation",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			path, err := resolveInstallationDirectory(directory)
			if err != nil {
				return err
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), 12*time.Minute)
			defer cancel()
			out := cmd.OutOrStdout()
			heading(out, "Start local installation")
			field(out, "Installation", path)
			fmt.Fprintln(out, "Checking installation and starting services…")
			url, err := installation.Up(ctx, path)
			if err != nil {
				return fmt.Errorf("startup stopped: %w\nCheck with tessera doctor --installation-dir %s", err, quote(path))
			}
			fmt.Fprintln(out, "\nWorkbench ready")
			field(out, "Open", url)
			return nil
		},
	}
	cmd.Flags().StringVar(&directory, "installation-dir", "", "installation directory (default: ~/.tessera)")
	return cmd
}

func installationDirectory() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", fmt.Errorf("locate home directory: %w", err)
	}
	return filepath.Join(home, ".tessera"), nil
}

func applicationInstallation() (string, error) {
	if c, err := currentConnection(); err == nil {
		return c.Installation, nil
	}
	if directory := os.Getenv("TESSERA_INSTALLATION_DIR"); directory != "" {
		return directory, nil
	}
	if installation.NativeBuild() {
		home, err := os.UserHomeDir()
		if err != nil {
			return "", err
		}
		return filepath.Join(home, ".tessera-personal"), nil
	}
	config, err := os.UserConfigDir()
	if err != nil {
		return "", err
	}
	path := filepath.Join(config, "tessera", "default-installation")
	data, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		return installationDirectory()
	}
	if err != nil {
		return "", err
	}
	directory := strings.TrimSpace(string(data))
	if !filepath.IsAbs(directory) {
		return "", errors.New("default installation must be an absolute path")
	}
	return directory, nil
}

func resolveInstallationDirectory(directory string) (string, error) {
	if directory == "" {
		var err error
		directory, err = applicationInstallation()
		if err != nil {
			return "", err
		}
	}
	path, err := filepath.Abs(directory)
	if err != nil {
		return "", fmt.Errorf("resolve installation directory: %w", err)
	}
	if resolved, err := filepath.EvalSymlinks(path); err == nil {
		path = resolved
	}
	return path, nil
}

func downCommand() *cobra.Command {
	return &cobra.Command{
		Use: "down", Short: "Stop the personal workbench", Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			path, err := resolveInstallationDirectory("")
			if err != nil {
				return err
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), 30*time.Second)
			defer cancel()
			if err := installation.Down(ctx, path); err != nil {
				return err
			}
			fmt.Fprintln(cmd.OutOrStdout(), "Personal workbench stopped.")
			return nil
		},
	}
}
