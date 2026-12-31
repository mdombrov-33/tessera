package commands

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"runtime"
	"time"

	"charm.land/huh/v2"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

func browserTrust(cmd *cobra.Command, c connection) (bool, error) {
	ctx, cancel := context.WithTimeout(cmd.Context(), 2*time.Minute)
	defer cancel()
	out := cmd.ErrOrStderr()
	_, port, err := installation.Existing(c.Installation)
	if err != nil {
		return false, err
	}
	if installation.BrowserTrusted(ctx, c.Installation) {
		if !installation.VerifyBrowserEndpoint(ctx, c.Installation, port) {
			return false, errors.New("could not verify the live localhost certificate")
		}
		fmt.Fprintln(out, "macOS user trust and live HTTPS verified.")
		return true, nil
	}
	if _, ok := terminal(os.Stdin); !ok {
		return false, errors.New("run tessera open in a terminal to review browser trust")
	}
	path, store, trust, err := installation.BrowserTrust(c.Installation, port)
	if err != nil {
		return false, err
	}
	var approve bool
	if err := runSetupPrompt(cmd, huh.NewConfirm().
		Title("Trust the Tessera localhost certificate?").
		Description("Add this installation’s self-signed HTTPS certificate to "+store+".\n"+quote(path)+"\nYour system may ask for permission.").
		Affirmative("Trust and open").Negative("Skip").Value(&approve)); err != nil {
		return false, err
	}
	if !approve {
		fmt.Fprintln(out, "Browser setup skipped. Run tessera open to try again.")
		return false, nil
	}
	fmt.Fprintln(out, "Updating user trust and checking live HTTPS…")
	if err := trust(ctx); err != nil {
		return false, errors.New("could not verify trust setup. Check the user certificate store and retry with tessera open")
	}
	fmt.Fprintln(out, "User trust updated. Live HTTPS verified.")
	return true, nil
}

func openBrowser(cmd *cobra.Command, c connection, url string) error {
	out := cmd.ErrOrStderr()
	var wait func(context.Context) bool
	if installation.Standalone(c.Installation) {
		approved, err := browserTrust(cmd, c)
		if !approved || err != nil {
			return err
		}
		token, confirm, err := installation.GrantExplore(c.Installation, c.Request.ProjectId.String(), c.Request.EnvironmentId.String())
		if err != nil {
			return err
		}
		wait = confirm
		url += "#tessera-login=" + token
	}
	ctx, cancel := context.WithTimeout(cmd.Context(), 10*time.Second)
	defer cancel()
	var launch *exec.Cmd
	switch runtime.GOOS {
	case "darwin":
		launch = exec.CommandContext(ctx, "/usr/bin/open", url)
	case "windows":
		launch = exec.CommandContext(ctx, "rundll32", "url.dll,FileProtocolHandler", url)
	default:
		launch = exec.CommandContext(ctx, "xdg-open", url)
	}
	if launch.Run() != nil {
		cancel()
		if wait != nil {
			wait(ctx)
		}
		return errors.New("could not launch a browser. Retry with tessera open")
	}
	if wait == nil {
		return nil
	}
	fmt.Fprintln(out, "Browser launched. Waiting for Explore…")
	if !wait(cmd.Context()) {
		return errors.New("Explore access unconfirmed. Check the browser for a certificate warning or sign-in error, then retry with tessera open")
	}
	fmt.Fprintln(out, "Explore confirmed for "+c.Request.ProjectName+" / "+c.Request.EnvironmentName+".")
	return nil
}
