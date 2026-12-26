//go:build linux

package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"time"
)

const cliPath = "/usr/local/bin/mbox"

func platformController() Controller {
	if os.Geteuid() == 0 {
		return unavailableController{}
	}
	info, err := os.Stat(cliPath)
	if err != nil || !info.Mode().IsRegular() || info.Mode().Perm()&0111 == 0 {
		return unavailableController{}
	}
	return cliController{run: runCLI}
}

func runCLI(args ...string) ([]byte, error) {
	// The CLI uses sudo -n for fixed systemctl operations. Do not start a
	// password prompt, an arbitrary command, or a root-owned GUI process.
	ctx, cancel := context.WithTimeout(context.Background(), 40*time.Second)
	defer cancel()
	c := exec.CommandContext(ctx, cliPath, args...)
	c.Env = []string{"PATH=/usr/bin:/bin", "LANG=C", "LC_ALL=C"}
	out, err := c.Output()
	if err != nil {
		if ctx.Err() != nil {
			return nil, errors.New("CLI timed out; refresh service status before retrying")
		}
		return nil, errors.New("CLI operation failed; check installed service, authorization and journal using mbox in the terminal")
	}
	return out, nil
}
