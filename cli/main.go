package main

import (
	"errors"
	"fmt"
	"os"

	"github.com/mdombrov-33/tessera/cli/internal/commands"
)

func main() {
	if err := commands.Execute(commands.NewRoot()); err != nil {
		if !errors.Is(err, commands.ErrNotReady) {
			fmt.Fprintln(os.Stderr, "Error:", err)
		}
		os.Exit(1)
	}
}
