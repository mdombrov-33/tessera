//go:build unix

package main

import (
	"os"
	"syscall"
)

func handoff(path string) error {
	return syscall.Exec(path, append([]string{path}, os.Args[1:]...), os.Environ())
}
