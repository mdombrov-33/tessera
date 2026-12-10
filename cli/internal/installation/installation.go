// Package installation creates private local installation files.
package installation

import (
	"crypto/rand"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

//go:embed compose.yaml
var compose []byte

//go:embed Caddyfile
var caddyfile []byte

// Create prepares a new installation directory. It does not start services,
// create the owner account, or install certificate trust.
func Create(directory, workspace string, port int) (string, error) {
	if strings.TrimSpace(directory) == "" {
		return "", errors.New("installation directory must not be empty")
	}
	if port < 1 || port > 65535 {
		return "", errors.New("invalid local HTTPS port")
	}
	path, err := filepath.Abs(directory)
	if err != nil {
		return "", fmt.Errorf("resolve installation directory: %w", err)
	}
	secret := make([]byte, 32)
	if _, err := rand.Read(secret); err != nil {
		return "", fmt.Errorf("generate database credential: %w", err)
	}
	password := hex.EncodeToString(secret)
	if err := os.Mkdir(path, 0o700); err != nil {
		return "", fmt.Errorf("create installation directory %s (choose a new directory; existing files are never overwritten): %w", path, err)
	}
	path, err = filepath.EvalSymlinks(path)
	if err != nil {
		return "", fmt.Errorf("resolve created installation directory: %w", err)
	}
	workspaceAbs, err := filepath.Abs(workspace)
	if err != nil {
		return "", fmt.Errorf("installation creation incomplete at %s: resolve workspace: %w", path, err)
	}
	workspacePath, err := filepath.EvalSymlinks(workspaceAbs)
	if err != nil {
		return "", fmt.Errorf("installation creation incomplete at %s: resolve workspace: %w", path, err)
	}
	settings := fmt.Sprintf("TESSERA_POSTGRES_PASSWORD=%s\nTESSERA_DATABASE_URL=postgresql://tessera:%s@postgres:5432/tessera\nTESSERA_HTTPS_PORT=%d\n", password, password, port)
	manifest, err := json.Marshal(struct {
		Version   int    `json:"version"`
		Workspace string `json:"workspace"`
		Port      int    `json:"port"`
	}{1, workspacePath, port})
	if err != nil {
		return "", fmt.Errorf("encode installation metadata: %w", err)
	}
	files := []struct {
		name string
		data []byte
		mode os.FileMode
	}{
		{"compose.yaml", compose, 0o600},
		{"Caddyfile", caddyfile, 0o644},
		{".env", []byte(settings), 0o600},
		{".gitignore", []byte("*\n"), 0o600},
		// Written last: its presence means the setup files were created completely.
		{"installation.json", manifest, 0o600},
	}
	for _, file := range files {
		f, err := os.OpenFile(filepath.Join(path, file.name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, file.mode)
		if err == nil {
			_, err = f.Write(file.data)
			if closeErr := f.Close(); err == nil {
				err = closeErr
			}
		}
		if err != nil {
			return "", fmt.Errorf("installation creation incomplete at %s; inspect it before retrying: %w", path, err)
		}
	}
	return path, nil
}

// Resume recognizes only complete installation scaffolds tied to this workspace.
func Resume(directory, workspace string) (bool, int, error) {
	info, err := os.Lstat(directory)
	if errors.Is(err, os.ErrNotExist) {
		return false, 0, nil
	}
	if err != nil || !info.IsDir() {
		return false, 0, errors.New("installation path already exists and is not a recognized installation")
	}
	data, err := os.ReadFile(filepath.Join(directory, "installation.json"))
	if err != nil || len(data) > 4096 {
		return false, 0, errors.New("installation path already exists and has no valid setup metadata")
	}
	var manifest struct {
		Version   int    `json:"version"`
		Workspace string `json:"workspace"`
		Port      int    `json:"port"`
	}
	if json.Unmarshal(data, &manifest) != nil || manifest.Version != 1 || manifest.Port < 1 || manifest.Port > 65535 {
		return false, 0, errors.New("installation setup metadata is invalid")
	}
	workspaceAbs, err := filepath.Abs(workspace)
	if err != nil {
		return false, 0, errors.New("installation does not match this workspace")
	}
	workspacePath, err := filepath.EvalSymlinks(workspaceAbs)
	if err != nil || workspacePath != manifest.Workspace {
		return false, 0, errors.New("installation does not match this workspace")
	}
	for _, name := range []string{"compose.yaml", ".env"} {
		if info, err := os.Stat(filepath.Join(directory, name)); err != nil || !info.Mode().IsRegular() {
			return false, 0, fmt.Errorf("installation is incomplete: missing %s", name)
		}
	}
	settings, err := os.ReadFile(filepath.Join(directory, ".env"))
	portLine := "TESSERA_HTTPS_PORT=" + strconv.Itoa(manifest.Port)
	portCount := 0
	portMatches := false
	for _, line := range strings.Split(string(settings), "\n") {
		if strings.HasPrefix(line, "TESSERA_HTTPS_PORT=") {
			portCount++
			portMatches = line == portLine
		}
	}
	if err != nil || portCount != 1 || !portMatches {
		return false, 0, errors.New("installation port does not match setup metadata")
	}
	return true, manifest.Port, nil
}
