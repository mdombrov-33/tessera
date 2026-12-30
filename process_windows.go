package main

import (
	"os"
	"os/exec"
	"os/signal"
)

func handoff(path string) error {
	cmd := exec.Command(path, os.Args[1:]...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	// Console interrupts reach both processes. Wait for the CLI's exit code.
	signal.Notify(make(chan os.Signal, 1), os.Interrupt)
	if err := cmd.Start(); err != nil {
		return err
	}
	cmd.Wait()
	os.Exit(cmd.ProcessState.ExitCode())
	return nil
}
