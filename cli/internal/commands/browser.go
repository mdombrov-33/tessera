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
	"github.com/mdombrov-33/tessera/cli/internal/diagnostics"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

func browserEvent(ctx context.Context, operation string, started time.Time, outcome, category string) {
	diagnostics.From(ctx).DebugContext(ctx, "browser", "operation", operation, "outcome", outcome,
		"duration_ms", time.Since(started).Milliseconds(), "version", version, "failure_category", category)
}

func browserTrust(cmd *cobra.Command, c connection) (approved bool, err error) {
	started := time.Now()
	defer func() {
		switch {
		case err != nil:
			browserEvent(cmd.Context(), "trust", started, "failure", "trust_check")
		case approved:
			browserEvent(cmd.Context(), "trust", started, "success", "")
		default:
			browserEvent(cmd.Context(), "trust", started, "skipped", "")
		}
	}()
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
	if _, ok := terminal(cmd.OutOrStdout()); !ok {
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
		started := time.Now()
		token, confirm, err := installation.GrantExplore(c.Installation, c.Request.ProjectId.String(), c.Request.EnvironmentId.String())
		if err != nil {
			browserEvent(cmd.Context(), "grant", started, "failure", "grant_unavailable")
			return err
		}
		browserEvent(cmd.Context(), "grant", started, "success", "")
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
	started := time.Now()
	if launch.Run() != nil {
		browserEvent(cmd.Context(), "launch", started, "failure", "browser_unavailable")
		cancel()
		if wait != nil {
			wait(ctx)
		}
		return errors.New("could not launch a browser. Retry with tessera open")
	}
	browserEvent(cmd.Context(), "launch", started, "success", "")
	if wait == nil {
		return nil
	}
	fmt.Fprintln(out, "Browser launched. Waiting for Explore…")
	started = time.Now()
	if !wait(cmd.Context()) {
		browserEvent(cmd.Context(), "explore", started, "unconfirmed", "missing_confirmation")
		return errors.New("Explore access unconfirmed. Check the browser for a certificate warning or sign-in error, then retry with tessera open")
	}
	browserEvent(cmd.Context(), "explore", started, "success", "")
	fmt.Fprintln(out, "Explore confirmed for "+c.Request.ProjectName+" / "+c.Request.EnvironmentName+".")
	return nil
}
