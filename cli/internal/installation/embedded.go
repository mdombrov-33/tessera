//go:build standalone

package installation

import _ "embed"

// The release builder supplies this archive in its temporary source tree.
//
//go:embed runtime.zip
var runtimeArchive []byte

func init() {
	embeddedRuntime = runtimeArchive
}
