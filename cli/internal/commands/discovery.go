package commands

import (
	"fmt"

	"github.com/mdombrov-33/tessera/cli/internal/setup"
	"github.com/spf13/cobra"
)

type integrationPlan = setup.Plan

func applyImport(root, entry, digest string) error {
	return setup.ApplyImport(root, entry, digest)
}

func chooseIntegrations(_ *cobra.Command, root string, opts appOptions) (integrationPlan, error) {
	return setup.Scripted(root, opts.manual), nil
}

func reviewIntegrations(cmd *cobra.Command, plan integrationPlan, root string) error {
	files, err := setup.Discover(root).Review(plan)
	if err != nil {
		return err
	}
	for _, line := range files {
		fmt.Fprintln(cmd.OutOrStdout(), line)
	}
	if plan.Agents {
		field(cmd.OutOrStdout(), "OpenAI Agents", "Register a tracing processor alongside existing processors")
	}
	return nil
}
