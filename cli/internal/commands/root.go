package commands

import (
	"context"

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
