package workspace

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

const workspaceReadme = `# Tessera workspace

This workspace is an early scaffold. Local setup and browser access are
still in development.

Repository-managed definitions will live here as their features become
available. Keep credentials and personal configuration out of Git.
`

const applicationReadme = `# Tessera workspace

Run tessera init from the application root to connect this checkout.
Start the application normally and make a model request. Use tessera open
to inspect traces and tessera doctor to check delivery.

Keep .local.json, credentials and provider keys out of Git. Review
connection.json for the project, environment and content capture policy.
`

func Create(directory string) (string, error) {
    return create(directory, workspaceReadme)
}

func CreateApplication(directory string) (string, error) {
    return create(directory, applicationReadme)
}

func create(directory, readme string) (string, error) {
	if strings.TrimSpace(directory) == "" {
		return "", errors.New("workspace directory must not be empty")
	}
	path, err := filepath.Abs(directory)
	if err != nil {
		return "", fmt.Errorf("resolve workspace directory: %w", err)
	}
	// Mkdir is exclusive: never write into an existing directory, even an empty one.
	if err := os.Mkdir(path, 0o755); err != nil {
		return "", fmt.Errorf("create workspace %s (choose a new directory; existing files are never overwritten): %w", path, err)
	}
	files := []struct{ name, content string }{
		{"README.md", readme},
		{".gitignore", "__pycache__/\n.local.json\n.env\n.env.*\n!.env.example\n"},
	}
	for _, file := range files {
		name := filepath.Join(path, file.name)
		f, err := os.OpenFile(name, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
		if err == nil {
			_, err = f.WriteString(file.content)
			if closeErr := f.Close(); err == nil {
				err = closeErr
			}
		}
		if err != nil {
			return "", fmt.Errorf("workspace creation incomplete at %s; inspect it before retrying: %w", path, err)
		}
	}
	return path, nil
}
