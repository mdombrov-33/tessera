package commands

import (
	"encoding/json"
	"errors"
	"os"
	"strings"

	"github.com/mdombrov-33/tessera/cli/internal/installation"
)

type receipt struct {
	ID    string
	State string
}

func readReceipt(path string) (receipt, error) {
	var result receipt
	info, err := os.Lstat(path)
	if err != nil {
		return result, err
	}
	invalid := errors.New("invalid delivery status")
	if !info.Mode().IsRegular() || info.Size() > 4096 || !installation.Private(path, info) {
		return result, invalid
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return result, err
	}
	if json.Unmarshal(raw, &result) != nil || result.ID == "" || len(result.ID) > 255 || strings.ContainsAny(result.ID, "\x00\r\n") {
		return result, invalid
	}
	switch result.State {
	case "accepted", "rejected", "dropped":
		return result, nil
	default:
		return result, invalid
	}
}

// Older integrations write only the last attempt. New integrations also keep
// the last accepted trace so later delivery failures cannot hide it.
func (c connection) delivery() (state, latest string, err error) {
	file := privateFile(c.Installation, c.Workspace)
	last, err := readReceipt(file + ".receipt")
	if err != nil && !errors.Is(err, os.ErrNotExist) {
		return "", "", err
	}
	accepted, err := readReceipt(file + ".accepted")
	if errors.Is(err, os.ErrNotExist) {
		if last.State == "accepted" {
			return last.State, last.ID, nil
		}
		return last.State, "", nil
	}
	if err != nil || accepted.State != "accepted" {
		return "", "", errors.New("invalid accepted delivery status")
	}
	// The SDK commits .accepted before .receipt. An interrupted second
	// write can leave an older accepted ID in the last-attempt file.
	if last.State == "" {
		last.State = "accepted"
	}
	return last.State, accepted.ID, nil
}
