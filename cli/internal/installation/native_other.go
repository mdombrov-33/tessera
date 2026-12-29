//go:build !darwin && !linux

package installation

import (
	"context"
	"errors"
	"os/exec"
)

func detach(*exec.Cmd) {}

func Down(context.Context, string) error {
	return errors.New("standalone runtime is unavailable on this platform")
}
