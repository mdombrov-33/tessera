package installation

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

// Up starts an installation that has already completed init. Unlike init, it
// never creates owner credentials, replaces the pinned CA, or changes trust.
func Up(ctx context.Context, path string) (string, error) {
	saved, err := readManifest(path)
	if errors.Is(err, os.ErrNotExist) {
		return "", errors.New("no installation here; run tessera init or select the existing directory with --installation-dir")
	}
	if err != nil {
		return "", fmt.Errorf("installation setup is incomplete or invalid; run tessera doctor: %w", err)
	}
	if saved.Native {
		if err := startNative(ctx, path, saved, ""); err != nil {
			return "", err
		}
		return WorkbenchURL(saved.Port), nil
	}
	certificate, err := os.ReadFile(filepath.Join(path, localCAFile))
	if err != nil {
		return "", errors.New("saved local CA is unavailable; resume tessera init with the original paths, or restore the saved certificate")
	}
	if _, err := parseLocalCA(certificate); err != nil {
		return "", errors.New("saved local CA is invalid; restore the original certificate before starting")
	}
	if _, err := CheckPrerequisites(ctx, path); err != nil {
		return "", err
	}
	compose := composeRunner(path, saved.Port)
	if err := runInspection(ctx, compose, nil, "--profile", "*", "config", "--quiet"); err != nil {
		return "", errors.New("Compose could not validate the installation; run tessera doctor")
	}
	// Refuse to let Compose silently provision a new database or CA in a
	// different Docker context or after one of the persistent volumes was lost.
	for _, name := range []string{"database", "caddy_data"} {
		if err := exec.CommandContext(ctx, "docker", "volume", "inspect", ProjectName(path)+"_"+name).Run(); err != nil {
			return "", fmt.Errorf("could not confirm installation volume %s; check your Docker context or restore the existing volume", name)
		}
	}
	if err := startDatabase(ctx, compose); err != nil {
		return "", err
	}
	current, err := startWorkbench(ctx, compose)
	if err != nil {
		return "", err
	}
	if !bytes.Equal(certificate, current) {
		return "", errors.New("the HTTPS proxy's CA changed; restore the original Caddy volume and certificate")
	}
	if err := verifyWorkbench(ctx, certificate, saved.Port); err != nil {
		return "", err
	}
	return WorkbenchURL(saved.Port), nil
}
