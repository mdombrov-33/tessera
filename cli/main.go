package main

import (
	"fmt"
	"os"

	"github.com/mdombrov-33/tessera/cli/internal/commands"
)

func main() {
	if err := commands.NewRoot().Execute(); err != nil {
		fmt.Fprintln(os.Stderr, "Error:", err)
		os.Exit(1)
	}
}
