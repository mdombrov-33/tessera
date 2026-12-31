//go:build !darwin && !linux && !windows

package launcher

import (
	"errors"
	"os"
)

var unsupported = errors.New("unsupported standalone platform")

func lockRelease(string) (*os.File, error) { return nil, unsupported }
func handoff(string) error                 { return unsupported }

func initialize(path string) error { return handoff(path) }
