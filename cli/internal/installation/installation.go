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
	"slices"
	"strconv"
	"strings"
)

//go:embed compose.yaml
var compose []byte

//go:embed Caddyfile
var caddyfile []byte

// Create prepares a new installation directory. It does not start services,
// create the owner account, or install certificate trust.
func Create(directory, workspace string, port int, image string) (string, error) {
	return create(directory, workspace, port, image, false)
}

// CreateForApplication publishes the installation before reserving the workspace.
func CreateForApplication(directory, workspace string, port int, image string) (string, error) {
	return create(directory, workspace, port, image, true)
}

func create(directory, workspace string, port int, image string, application bool) (string, error) {
	if strings.TrimSpace(directory) == "" {
		return "", errors.New("installation directory must not be empty")
	}
	if port < 1 || port > 65535 {
		return "", errors.New("invalid local HTTPS port")
	}
	if !validImage(image) && !(NativeBuild() && image == "native") {
		return "", errors.New("invalid application image identifier")
	}
	path, err := filepath.Abs(directory)
	if err != nil {
		return "", fmt.Errorf("resolve installation directory: %w", err)
	}
	if image == "native" {
		workspacePath, err := filepath.Abs(workspace)
		if err != nil {
			return "", err
		}
		return createNative(path, workspacePath, port)
	}
	secret := make([]byte, 32)
	if _, err := rand.Read(secret); err != nil {
		return "", fmt.Errorf("generate database credential: %w", err)
	}
	password := hex.EncodeToString(secret)
	workspacePath, err := filepath.Abs(workspace)
	if err != nil {
		return "", err
	}
	if !application {
		workspacePath, err = filepath.EvalSymlinks(workspacePath)
		if err != nil {
			return "", err
		}
	}
	stage, err := os.MkdirTemp(filepath.Dir(path), ".tessera-")
	if err != nil {
		return "", err
	}
	defer os.RemoveAll(stage)
	if err := protectDirectory(stage); err != nil {
		return "", err
	}
	settings := fmt.Sprintf("TESSERA_POSTGRES_PASSWORD=%s\nTESSERA_DATABASE_URL=postgresql://tessera:%s@postgres:5432/tessera\nTESSERA_HTTPS_PORT=%d\n", password, password, port)
	saved := manifest{Version: 1, Workspace: workspacePath, Port: port, Image: image}
	if ids, err := runtimeImages(releaseRuntime); err == nil && slices.Contains(ids, image) {
		saved.Runtime = releaseRuntime
	}
	manifest, err := json.Marshal(saved)
	if err != nil {
		return "", fmt.Errorf("encode installation metadata: %w", err)
	}
	files := []struct {
		name string
		data []byte
		mode os.FileMode
	}{
		{"compose.yaml", []byte(strings.ReplaceAll(string(compose), "image: tessera:local", "image: "+image)), 0o600},
		{"Caddyfile", caddyfile, 0o644},
		{".env", []byte(settings), 0o600},
		{".gitignore", []byte("*\n"), 0o600},
		// Written last: its presence means the setup files were created completely.
		{"installation.json", manifest, 0o600},
	}
	for _, file := range files {
		f, err := os.OpenFile(filepath.Join(stage, file.name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, file.mode)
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
	if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
		return "", errors.New("installation already exists")
	}
	if err := os.Rename(stage, path); err != nil {
		return "", err
	}
	return filepath.EvalSymlinks(path)
}

type manifest struct {
	Bundle    string `json:"bundle,omitempty"`
	Native    bool   `json:"native,omitempty"`
	Version   int    `json:"version"`
	Workspace string `json:"workspace"`
	Port      int    `json:"port"`
	Image     string `json:"image,omitempty"`
	Runtime   string `json:"runtime,omitempty"`
}

// Existing returns the pinned installation independently of its first workspace.
func Existing(directory string) (string, int, error) {
	saved, err := readManifest(directory)
	if err != nil {
		return "", 0, err
	}
	return saved.Workspace, saved.Port, nil
}

// Resume recognizes only complete installation scaffolds tied to this workspace.
func Resume(directory, workspace string) (bool, int, error) {
	saved, err := readManifest(directory)
	if errors.Is(err, os.ErrNotExist) {
		return false, 0, nil
	}
	if err != nil {
		return false, 0, err
	}
	workspacePath, err := filepath.Abs(workspace)
	if err == nil {
		workspacePath, err = filepath.EvalSymlinks(workspacePath)
	}
	if err != nil || workspacePath != saved.Workspace {
		return false, 0, errors.New("installation does not match this workspace")
	}
	return true, saved.Port, nil
}

func readManifest(directory string) (manifest, error) {
	var saved manifest
	info, err := os.Lstat(directory)
	if errors.Is(err, os.ErrNotExist) {
		return saved, err
	}
	if err != nil || !info.IsDir() {
		return saved, errors.New("installation path already exists and is not a recognized installation")
	}
	private := Private(directory, info)
	metadata := filepath.Join(directory, "installation.json")
	info, err = os.Stat(metadata)
	if err != nil || !info.Mode().IsRegular() || info.Size() > 4096 {
		return saved, errors.New("installation path already exists and has no valid setup metadata")
	}
	data, err := os.ReadFile(metadata)
	if err != nil || len(data) > 4096 {
		return saved, errors.New("installation path already exists and has no valid setup metadata")
	}
	if json.Unmarshal(data, &saved) != nil || saved.Version != 1 ||
		saved.Port < 1 || saved.Port > 65535 || !filepath.IsAbs(saved.Workspace) || (saved.Image != "" && !validImage(saved.Image)) {
		return saved, errors.New("installation setup metadata is invalid")
	}
	if saved.Native {
		if saved.Image != "" || saved.Runtime != "" || !private {
			return saved, errors.New("invalid standalone installation metadata")
		}
		for _, name := range []string{"server.key", localCAFile} {
			file, err := os.Lstat(filepath.Join(directory, name))
			if err != nil || !file.Mode().IsRegular() || !Private(filepath.Join(directory, name), file) {
				return saved, errors.New("missing or unsafe standalone certificate files")
			}
		}
		return saved, nil
	}
	if saved.Bundle != "" {
		return saved, errors.New("invalid Compose installation metadata")
	}
	if saved.Runtime != "" {
		if ids, err := runtimeImages(saved.Runtime); err != nil || !slices.Contains(ids, saved.Image) {
			return saved, errors.New("installation runtime does not match the saved image")
		}
	}
	for _, name := range []string{"compose.yaml", ".env"} {
		if info, err := os.Stat(filepath.Join(directory, name)); err != nil || !info.Mode().IsRegular() {
			return saved, fmt.Errorf("installation is incomplete: missing %s", name)
		}
	}
	settings, err := os.ReadFile(filepath.Join(directory, ".env"))
	portLine := "TESSERA_HTTPS_PORT=" + strconv.Itoa(saved.Port)
	portCount := 0
	portMatches := false
	for _, line := range strings.Split(string(settings), "\n") {
		if strings.HasPrefix(line, "TESSERA_HTTPS_PORT=") {
			portCount++
			portMatches = line == portLine
		}
	}
	if err != nil || portCount != 1 || !portMatches {
		return saved, errors.New("installation port does not match setup metadata")
	}
	return saved, nil
}
