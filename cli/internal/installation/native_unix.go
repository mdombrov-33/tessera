//go:build darwin || linux

package installation

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"time"
)

func detach(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{Setsid: true}
}

func Down(ctx context.Context, path string) error {
	saved, err := readManifest(path)
	if err != nil {
		return err
	}
	if !saved.Native {
		return errors.New("this command requires a personal standalone installation")
	}
	lock, err := os.Open(filepath.Join(path, "running.lock"))
	if err != nil {
		return err
	}
	defer lock.Close()
	request := filepath.Join(path, "stop.request")
	f, err := os.OpenFile(request, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err == nil {
		f.Close()
	} else if !errors.Is(err, os.ErrExist) {
		return err
	}
	for {
		err := syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB)
		if err == nil {
			return nil
		}
		if !errors.Is(err, syscall.EWOULDBLOCK) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(100 * time.Millisecond):
		}
	}
}
