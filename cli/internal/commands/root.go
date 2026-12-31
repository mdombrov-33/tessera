package commands

import (
	"context"
	"errors"
	"time"

	"github.com/mdombrov-33/tessera/cli/internal/diagnostics"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/spf13/cobra"
)

var version = "development"

func NewRoot() *cobra.Command {
	return newRoot(installation.CheckPrerequisites, installation.StartWithRecovery)
}

func newRoot(check func(context.Context, string) (string, error), start func(context.Context, string, string, string, int, bool) error) *cobra.Command {
	root := &cobra.Command{Use: "tessera", Version: version, Short: "Set up and operate a Tessera installation", SilenceUsage: true, SilenceErrors: true}
	root.AddCommand(initCommand(check, start), inspectionCommand(false), inspectionCommand(true), upCommand(), openCommand(), disconnectCommand(), runCommand())
	if installation.NativeBuild() {
		root.AddCommand(downCommand())
	}
	return root
}

// Execute injects diagnostics before Cobra dispatch and records the command outcome.
func Execute(root *cobra.Command) error {
	logger := diagnostics.New(root.ErrOrStderr())
	ctx := root.Context()
	if ctx == nil {
		ctx = context.Background()
	}
	started := time.Now()
	cmd, err := root.ExecuteContextC(diagnostics.With(ctx, logger))
	outcome, category := "success", ""
	if err != nil {
		outcome, category = "failure", "command"
		switch {
		case errors.Is(err, ErrNotReady):
			category = "not_ready"
		case errors.Is(err, context.Canceled):
			category = "canceled"
		case errors.Is(err, context.DeadlineExceeded):
			category = "timeout"
		}
	}
	logger.DebugContext(ctx, "command", "operation", cmd.Name(), "outcome", outcome, "category", category, "version", version, "duration", time.Since(started))
	return err
}
