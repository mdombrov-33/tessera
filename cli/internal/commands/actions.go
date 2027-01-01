package commands

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	urlpkg "net/url"
	"os"
	"os/exec"
	"path/filepath"
	"time"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

func currentConnection() (connection, error) {
	workspace, err := resolveTarget("tessera")
	if err != nil {
		return connection{}, err
	}
	raw, err := os.ReadFile(filepath.Join(workspace, ".local.json"))
	if err != nil {
		return connection{}, errors.New("run tessera init in your application directory first")
	}
	var directory string
	if json.Unmarshal(raw, &directory) != nil || !filepath.IsAbs(directory) {
		return connection{}, errors.New("invalid local installation path")
	}
	return readConnection(directory, workspace)
}

func openCommand() *cobra.Command {
	var printOnly bool
	var directory string
	cmd := &cobra.Command{Use: "open", Short: "Open the workbench for this application", Args: cobra.NoArgs, RunE: func(cmd *cobra.Command, _ []string) error {
		if cmd.Flags().Changed("installation-dir") {
			return openCompose(cmd, directory, printOnly)
		}
		c, err := currentConnection()
		if err != nil {
			return err
		}
		if err := c.verifyOrStart(cmd.Context(), cmd.ErrOrStderr(), installation.Standalone(c.Installation)); err != nil {
			return err
		}
		url := c.scope() + "/explore"
		state, latest, err := c.delivery()
		if err != nil {
			return err
		}
		if latest != "" {
			url += "?trace=" + urlpkg.QueryEscape(latest)
		} else {
			fmt.Fprintln(cmd.ErrOrStderr(), "No trace received yet. Start your app and send a supported request.")
		}
		if state == "dropped" || state == "rejected" {
			fmt.Fprintln(cmd.ErrOrStderr(), "Last trace "+state+". Check tessera doctor and the application diagnostics.")
		}
		fmt.Fprintln(cmd.OutOrStdout(), url)
		if printOnly {
			return nil
		}
		return openBrowser(cmd, c, url)
	}}
	cmd.Flags().StringVar(&directory, "installation-dir", "", "open a Compose installation without an application connection")
	cmd.Flags().BoolVar(&printOnly, "print", false, "print the link without starting a browser")
	return cmd
}

func openCompose(cmd *cobra.Command, directory string, printOnly bool) error {
	if directory == "" {
		return errors.New("provide the Compose installation directory")
	}
	path, err := resolveInstallationDirectory(directory)
	if err != nil {
		return err
	}
	_, port, err := installation.Existing(path)
	if err != nil {
		return err
	}
	if installation.Standalone(path) {
		return errors.New("run tessera open from the connected application directory")
	}
	url := installation.WorkbenchURL(port)
	fmt.Fprintln(cmd.OutOrStdout(), url)
	if printOnly {
		return nil
	}
	return openBrowser(cmd, connection{Installation: path}, url)
}

func runCommand() *cobra.Command {
	return &cobra.Command{Use: "run -- <node|bun> [arguments...]", Short: "Run an app with the JavaScript model-call integration", Args: cobra.MinimumNArgs(1), RunE: func(cmd *cobra.Command, args []string) error {
		c, err := currentConnection()
		if err != nil {
			return err
		}
		script := filepath.Join(c.Workspace, "trace.mjs")
		flag := "--import"
		switch args[0] {
		case "bun":
			flag = "--preload"
		case "node":
		default:
			return errors.New("use node or bun as the application command")
		}
		child := exec.CommandContext(cmd.Context(), args[0], append([]string{flag, script}, args[1:]...)...)
		child.Stdin, child.Stdout, child.Stderr = os.Stdin, os.Stdout, os.Stderr
		child.Env = append(os.Environ(), "TESSERA_PRELOAD=1")
		return child.Run()
	}}
}

func disconnectCommand() *cobra.Command {
	return &cobra.Command{Use: "disconnect", Short: "Revoke the application ingestion credential", Args: cobra.NoArgs, RunE: func(cmd *cobra.Command, _ []string) error {
		c, err := currentConnection()
		if err != nil {
			return err
		}
		password := os.Getenv("TESSERA_OWNER_PASSWORD")
		if password == "" && !installation.Standalone(c.Installation) {
			if _, ok := terminal(os.Stdin); !ok {
				return errors.New("set TESSERA_OWNER_PASSWORD or use a terminal")
			}
			if err := promptPassword(cmd, &password); err != nil {
				return err
			}
		}
		if err := installation.ValidateCredentials("owner", password); err != nil && !installation.Standalone(c.Installation) {
			return err
		}
		ctx, cancel := context.WithTimeout(cmd.Context(), 30*time.Second)
		defer cancel()
		s, err := login(ctx, c.Installation, c.Origin, password)
		if err != nil {
			return err
		}
		defer s.logout(ctx)
		result, err := s.client.RevokeCredentialWithResponse(ctx, c.Request.ProjectId.String(), c.Request.CredentialId.String(), s.authorize)
		if err != nil || result.JSON200 == nil {
			return errors.New("could not confirm credential revocation")
		}
		fmt.Fprintln(cmd.OutOrStdout(), "Credential revoked. Existing traces remain available.")
		return nil
	}}
}
