//go:build darwin || linux || windows

package installation

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"time"
)

var errLocked = errors.New("runtime is running")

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
		err := tryLock(lock)
		if err == nil {
			return nil
		}
		if !errors.Is(err, errLocked) {
			return err
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(100 * time.Millisecond):
		}
	}
}
