package commands

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"time"

	"github.com/google/uuid"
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
	cmd := &cobra.Command{Use: "open", Short: "Open this application's latest trace in the workbench", Args: cobra.NoArgs, RunE: func(cmd *cobra.Command, _ []string) error {
		c, err := currentConnection()
		if err != nil {
			return err
		}
		if err := c.verify(cmd.Context()); err != nil {
			return err
		}
		url := c.scope() + "/explore"
		raw, err := os.ReadFile(privateFile(c.Installation, c.Workspace) + ".receipt")
		if errors.Is(err, os.ErrNotExist) {
			fmt.Fprintln(cmd.ErrOrStderr(), "No trace received yet. Run the connected application.")
		}
		if err == nil {
			var receipt struct {
				ID    uuid.UUID
				State string
			}
			if json.Unmarshal(raw, &receipt) != nil {
				return errors.New("invalid delivery status")
			}
			if receipt.State == "accepted" {
				url += "?trace=" + receipt.ID.String()
			} else {
				fmt.Fprintln(cmd.ErrOrStderr(), "Last trace "+receipt.State+". Check tessera doctor and the application diagnostics.")
			}
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
		fmt.Fprintln(cmd.OutOrStdout(), url)
		if printOnly {
			return nil
		}
		var launch *exec.Cmd
		switch runtime.GOOS {
		case "darwin":
			launch = exec.CommandContext(cmd.Context(), "open", url)
		case "windows":
			launch = exec.CommandContext(cmd.Context(), "rundll32", "url.dll,FileProtocolHandler", url)
		default:
			launch = exec.CommandContext(cmd.Context(), "xdg-open", url)
		}
		if launch.Run() != nil {
			return errors.New("could not start a browser; open the printed address")
		}
		return nil
	}}
	cmd.Flags().BoolVar(&printOnly, "print", false, "print the link without starting a browser")
	return cmd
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
		if password == "" {
			if _, ok := terminal(os.Stdin); !ok {
				return errors.New("set TESSERA_OWNER_PASSWORD or use a terminal")
			}
			if err := promptPassword(cmd, &password); err != nil {
				return err
			}
		}
		if err := installation.ValidateCredentials("owner", password); err != nil {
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
