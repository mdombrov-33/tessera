//go:build !windows

package installation

import "os"

func protectDirectory(string) error { return nil }

func Private(_ string, info os.FileInfo) bool { return info.Mode().Perm()&0077 == 0 }
