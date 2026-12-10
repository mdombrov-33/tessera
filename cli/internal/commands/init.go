package commands

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"charm.land/huh/v2"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/mdombrov-33/tessera/cli/internal/workspace"
	"github.com/spf13/cobra"
)

func initCommand(check func(context.Context, string) (string, error), start func(context.Context, string, string, string, int, bool) error) *cobra.Command {
	var directory string
	var yes, resetOwner bool
	var installationDir string
	var port int
	init := &cobra.Command{
		Use:   "init",
		Short: "Prepare a Tessera workspace and local installation",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			var password string
			if yes && resetOwner {
				return errors.New("password reset requires interactive confirmation")
			}
			const owner = "owner"
			if installationDir == "" {
				var err error
				installationDir, err = installationDirectory()
				if err != nil {
					return err
				}
			}
			if !yes {
				info, err := os.Stdin.Stat()
				if err != nil || info.Mode()&os.ModeCharDevice == 0 {
					return errors.New("interactive input unavailable; use --yes for non-interactive initialization")
				}
				fmt.Fprintln(cmd.OutOrStdout(), "Tessera / Set up a local installation")
				if !cmd.Flags().Changed("dir") {
					fmt.Fprintln(cmd.OutOrStdout(), "\nWorkspace")
					if err := runSetupPrompt(cmd, huh.NewInput().Title("Workspace directory").Value(&directory)); err != nil {
						return fmt.Errorf("setup canceled: %w", err)
					}
				}
				if strings.TrimSpace(directory) == "" {
					return errors.New("workspace directory must not be empty")
				}
				abs, err := filepath.Abs(directory)
				if err != nil {
					return fmt.Errorf("resolve workspace directory: %w", err)
				}
				absInstallation, err := filepath.Abs(installationDir)
				if err != nil {
					return fmt.Errorf("resolve installation directory: %w", err)
				}
				resume, savedPort, err := setupTargets(directory, installationDir)
				if err != nil {
					return err
				}
				if resume {
					if cmd.Flags().Changed("port") && port != savedPort {
						return errors.New("the requested port differs from the existing installation")
					}
					port = savedPort
				}
				passwordPrompt := "Choose an owner password (at least 12 characters)"
				if resetOwner {
					if !resume {
						return errors.New("password reset requires an existing installation")
					}
					passwordPrompt = "Choose a new owner password (at least 12 characters)"
				} else if resume {
					passwordPrompt = "Enter your existing owner password"
				}
				fmt.Fprintln(cmd.OutOrStdout(), "\nOwner account")
				if err := runSetupPrompt(cmd, huh.NewInput().Title(passwordPrompt).EchoMode(huh.EchoModePassword).Value(&password)); err != nil {
					return fmt.Errorf("setup canceled: %w", err)
				}
				if !resume || resetOwner {
					var confirmation string
					if err := runSetupPrompt(cmd, huh.NewInput().Title("Confirm owner password").EchoMode(huh.EchoModePassword).Value(&confirmation)); err != nil {
						return fmt.Errorf("setup canceled: %w", err)
					}
					if password != confirmation {
						return errors.New("passwords do not match; no files were created")
					}
				}
				if err := installation.ValidateCredentials(owner, password); err != nil {
					return err
				}
				confirmed := false
				fmt.Fprintf(cmd.OutOrStdout(), "\nReview setup\n\nWorkspace     %s\nInstallation  %s\nWorkbench     %s\n\n",
					abs, absInstallation, installation.WorkbenchURL(port))
				prompt := "Create the workspace and start Tessera?"
				if resume {
					prompt = "Resume the existing installation?"
				}
				action := "Continue"
				if resetOwner {
					prompt = "Replace the owner password and sign out existing owner sessions?"
					action = "Reset password"
				}
				if err := runSetupPrompt(cmd, huh.NewConfirm().Title(prompt).Affirmative(action).Negative("Cancel").Value(&confirmed)); err != nil {
					return fmt.Errorf("setup canceled: %w", err)
				}
				if !confirmed {
					fmt.Fprintln(cmd.OutOrStdout(), "Canceled. No changes were made.")
					return nil
				}
			} else {
				password = os.Getenv("TESSERA_OWNER_PASSWORD")
				if err := installation.ValidateCredentials(owner, password); err != nil {
					return errors.New("non-interactive setup requires TESSERA_OWNER_PASSWORD with at least 12 characters")
				}
			}
			if port < 1 || port > 65535 {
				return errors.New("port must be between 1 and 65535")
			}
			resume, savedPort, err := setupTargets(directory, installationDir)
			if err != nil {
				return err
			}
			if resume {
				if cmd.Flags().Changed("port") && port != savedPort {
					return errors.New("the requested port differs from the existing installation")
				}
				port = savedPort
			}
			if !yes {
				fmt.Fprintln(cmd.OutOrStdout(), "\nChecking Docker and preparing the application image…")
			}
			checkCtx, checkCancel := context.WithTimeout(cmd.Context(), 10*time.Minute)
			checkDirectory := ""
			if resume {
				checkDirectory = installationDir
			}
			image, err := check(checkCtx, checkDirectory)
			checkCancel()
			if err != nil {
				return fmt.Errorf("setup prerequisites: %w", err)
			}
			path := directory
			installationPath := installationDir
			if !resume {
				if !yes {
					fmt.Fprintln(cmd.OutOrStdout(), "Writing workspace and installation files…")
				}
				path, err = workspace.Create(directory)
				if err != nil {
					return err
				}
				installationPath, err = installation.Create(installationDir, path, port, image)
				if err != nil {
					return fmt.Errorf("workspace created at %s, but installation setup failed: %w", path, err)
				}
			} else {
				path, err = filepath.Abs(directory)
				if err != nil {
					return fmt.Errorf("resolve workspace directory: %w", err)
				}
				installationPath, err = filepath.Abs(installationDir)
				if err == nil {
					installationPath, err = filepath.EvalSymlinks(installationPath)
				}
				if err != nil {
					return fmt.Errorf("resolve installation directory: %w", err)
				}
			}
			if !yes {
				fmt.Fprintln(cmd.OutOrStdout(), "Starting services and checking HTTPS…")
			}
			ctx, cancel := context.WithTimeout(cmd.Context(), 2*time.Minute)
			defer cancel()
			if err := start(ctx, installationPath, owner, password, port, resetOwner); err != nil {
				return fmt.Errorf("setup stopped: %w; workspace and installation files remain at %s and %s; rerun init with the same paths to retry", err, path, installationPath)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "\nTessera / Local workbench is running\n\nWorkspace     %s\nInstallation  %s\nWorkbench     %s\nSign in as    %s\n",
				path, installationPath, installation.WorkbenchURL(port), owner)
			fmt.Fprintln(cmd.OutOrStdout(), "\nCheck the installation with tessera status. Use --installation-dir if you chose a custom location.")
			if yes {
				fmt.Fprintln(cmd.OutOrStdout(), "Browser trust was unchanged.")
				return nil
			}
			certificate, store, installTrust, err := installation.BrowserTrust(installationPath, port)
			if err != nil {
				return fmt.Errorf("HTTPS service is running, but browser trust setup is unavailable: %w", err)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "\nTessera uses a private certificate authority for local HTTPS. Trusting it lets certificates it signs be accepted by browsers using %s.\n", store)
			var trusted bool
			if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Trust this installation’s certificate authority?").Affirmative("Trust").Negative("Skip").Value(&trusted)); err != nil {
				return fmt.Errorf("HTTPS service is running, but browser trust setup was canceled: %w", err)
			}
			if !trusted {
				fmt.Fprintln(cmd.OutOrStdout(), "Browser trust skipped. Run init again with the same paths to finish setup.")
				return nil
			}
			trustCtx, trustCancel := context.WithTimeout(cmd.Context(), 2*time.Minute)
			defer trustCancel()
			if err := installTrust(trustCtx); err != nil {
				return fmt.Errorf("HTTPS service is running, but trust setup failed for %s: %w; rerun init with the same paths to retry", certificate, err)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "Certificate added to %s. Open %s in a browser using that store.\n", store, installation.WorkbenchURL(port))
			return nil
		},
	}
	init.Flags().StringVar(&directory, "dir", "./tessera", "workspace directory to create")
	init.Flags().StringVar(&installationDir, "installation-dir", "", "new installation directory (default: ~/.tessera)")
	init.Flags().IntVar(&port, "port", 8443, "local HTTPS port")
	init.Flags().BoolVarP(&yes, "yes", "y", false, "create without interactive prompts")
	init.Flags().BoolVar(&resetOwner, "reset-owner-password", false, "reset the owner password for this existing local installation")
	return init
}

func runSetupPrompt(cmd *cobra.Command, field huh.Field) error {
	form := huh.NewForm(huh.NewGroup(field)).WithOutput(cmd.OutOrStdout())
	if os.Getenv("NO_COLOR") != "" || os.Getenv("TERM") == "dumb" {
		form.WithTheme(huh.ThemeFunc(huh.ThemeBase))
	}
	return form.RunWithContext(cmd.Context())
}

func setupTargets(workspaceDir, installationDir string) (bool, int, error) {
	resume, port, err := installation.Resume(installationDir, workspaceDir)
	if err != nil {
		return false, 0, err
	}
	if resume {
		return true, port, nil
	}
	if err := validateTargets(workspaceDir, installationDir); err != nil {
		return false, 0, err
	}
	return false, 0, nil
}

func validateTargets(workspaceDir, installationDir string) error {
	absWorkspace, err := resolveTarget(workspaceDir)
	if err != nil {
		return fmt.Errorf("resolve workspace directory: %w", err)
	}
	absInstallation, err := resolveTarget(installationDir)
	if err != nil {
		return fmt.Errorf("resolve installation directory: %w", err)
	}
	for _, paths := range [][2]string{{absWorkspace, absInstallation}, {absInstallation, absWorkspace}} {
		rel, err := filepath.Rel(paths[0], paths[1])
		if err != nil {
			return fmt.Errorf("compare setup paths: %w", err)
		}
		if rel == "." || (rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator))) {
			return errors.New("workspace and installation directories must be separate")
		}
	}
	for _, path := range []string{absWorkspace, absInstallation} {
		if _, err := os.Lstat(path); err == nil {
			return fmt.Errorf("path already exists: %s; choose a new path", path)
		} else if !errors.Is(err, os.ErrNotExist) {
			return fmt.Errorf("check %s: %w", path, err)
		}
	}
	return nil
}

func resolveTarget(path string) (string, error) {
	if strings.TrimSpace(path) == "" {
		return "", errors.New("directory must not be empty")
	}
	abs, err := filepath.Abs(path)
	if err != nil {
		return "", err
	}
	parent, err := filepath.EvalSymlinks(filepath.Dir(abs))
	if err != nil {
		return "", fmt.Errorf("parent directory must exist: %w", err)
	}
	return filepath.Join(parent, filepath.Base(abs)), nil
}
