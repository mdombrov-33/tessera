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
	var yes, resetOwner, capture, manual bool
	var project, environment string
	var installationDir string
	var port int
	init := &cobra.Command{
		Use:   "init",
		Short: "Connect this application to a local Tessera workbench",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			var password string
			var reviewedResume bool
			if yes && resetOwner {
				return errors.New("password reset requires interactive confirmation")
			}
			const owner = "owner"
			app := !resetOwner && (!cmd.Flags().Changed("dir") || cmd.Flags().Changed("project") || cmd.Flags().Changed("environment") || capture || manual)
			if installationDir == "" {
				var err error
				if app {
					installationDir, err = applicationInstallation()
				} else {
					installationDir, err = installationDirectory()
				}
				if err != nil {
					return err
				}
			}
			if app {
				return initializeApp(cmd, check, start, appOptions{directory, installationDir, port, yes, capture, manual, project, environment})
			}
			if installation.NativeBuild() {
				check = installation.CheckComposePrerequisites
			}
			if !yes {
				choice, err := reviewSetup(cmd, directory, installationDir, port, resetOwner)
				if err != nil || choice.directory == "" {
					return err
				}
				directory, password, port = choice.directory, choice.password, choice.port
				reviewedResume = choice.resume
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
			if !yes && (reviewedResume != resume || (resume && savedPort != port)) {
				return errors.New("setup targets changed during review; run init again to confirm the current installation")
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
				return fmt.Errorf("setup stopped: %w\nFiles remain in %s and %s. Resume with\n%s", err, path, installationPath, retrySetup(path, installationPath))
			}
			out := cmd.OutOrStdout()
			fmt.Fprintln(out)
			heading(out, "Local installation")
			field(out, "Workbench", "Ready  "+installation.WorkbenchURL(port))
			field(out, "Workspace", path)
			field(out, "Installation", installationPath)
			field(out, "Sign in as", owner)
			fmt.Fprintln(out, "Check with tessera status --installation-dir "+quote(installationPath))
			retry := retrySetup(path, installationPath)
			if yes {
				field(out, "Browser trust", "Unchanged")
				return nil
			}
			certificate, store, installTrust, err := installation.BrowserTrust(installationPath, port)
			if err != nil {
				return fmt.Errorf("HTTPS service is running, but browser trust setup is unavailable: %w\nRetry with %s", err, retry)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "\nTessera uses a private certificate authority for local HTTPS. Trusting it lets certificates it signs be accepted by browsers using %s. Your operating system may ask for permission.\n", store)
			var trusted bool
			if err := runSetupPrompt(cmd, huh.NewConfirm().Title("Trust this installation’s certificate authority?").Affirmative("Trust").Negative("Skip").Value(&trusted)); err != nil {
				return fmt.Errorf("HTTPS service is running, but browser trust setup was canceled: %w\nRetry with %s", err, retry)
			}
			if !trusted {
				field(out, "Browser trust", "Skipped. Your browser may warn about this address.")
				fmt.Fprintln(out, "To revisit trust, run "+retry)
				return nil
			}
			trustCtx, trustCancel := context.WithTimeout(cmd.Context(), 2*time.Minute)
			defer trustCancel()
			if err := installTrust(trustCtx); err != nil {
				return fmt.Errorf("HTTPS service is running, but trust setup failed for %s: %w\nRetry with %s", certificate, err, retry)
			}
			fmt.Fprintf(cmd.OutOrStdout(), "Certificate added to %s. Open %s in a browser using that store.\n", store, installation.WorkbenchURL(port))
			return nil
		},
	}
	init.Flags().StringVar(&directory, "dir", "./tessera", "workspace directory to create")
	init.Flags().StringVar(&installationDir, "installation-dir", "", "new installation directory (default: ~/.tessera)")
	init.Flags().IntVar(&port, "port", 8443, "local HTTPS port")
	init.Flags().BoolVarP(&yes, "yes", "y", false, "create without interactive prompts")
	init.Flags().BoolVar(&capture, "capture-content", false, "include approved model inputs and outputs")
	init.Flags().BoolVar(&manual, "manual", false, "only provide explicit instrumentation")
	init.Flags().StringVar(&project, "project", "", "existing project ID or new project name (default: repository name)")
	init.Flags().StringVar(&environment, "environment", "", "existing environment ID or new environment name (default: Development)")
	init.Flags().BoolVar(&resetOwner, "reset-owner-password", false, "reset the owner password for this existing local installation")
	return init
}

type setupChoice struct {
	directory, password string
	resume              bool
	port                int
}

func reviewSetup(cmd *cobra.Command, directory, installationDir string, requestedPort int, resetOwner bool) (setupChoice, error) {
	out := cmd.OutOrStdout()
	_, inputTTY := terminal(os.Stdin)
	_, outputTTY := terminal(out)
	if !inputTTY || !outputTTY {
		return setupChoice{}, errors.New("interactive terminal unavailable; use --yes and set TESSERA_OWNER_PASSWORD for non-interactive initialization")
	}
	heading(out, "Local setup")
	edit := !cmd.Flags().Changed("dir")

	for {
		port := requestedPort
		var password string
		step(out, 1, "Choose where to keep project files.")
		field(out, "Private files", installationDir)
		if edit {
			if err := runSetupPrompt(cmd, huh.NewInput().Title("Workspace directory").Value(&directory)); err != nil {
				return setupChoice{}, fmt.Errorf("setup canceled: %w", err)
			}
		} else {
			field(out, "Workspace", directory)
		}
		if strings.TrimSpace(directory) == "" {
			return setupChoice{}, errors.New("workspace directory must not be empty")
		}
		abs, err := filepath.Abs(directory)
		if err != nil {
			return setupChoice{}, fmt.Errorf("resolve workspace directory: %w", err)
		}
		absInstallation, err := filepath.Abs(installationDir)
		if err != nil {
			return setupChoice{}, fmt.Errorf("resolve installation directory: %w", err)
		}
		resume, savedPort, err := setupTargets(directory, installationDir)
		if err != nil {
			return setupChoice{}, err
		}
		if resume {
			if cmd.Flags().Changed("port") && port != savedPort {
				return setupChoice{}, errors.New("the requested port differs from the existing installation")
			}
			port = savedPort
		}
		passwordPrompt := "Choose an owner password (at least 12 characters)"
		if resetOwner {
			if !resume {
				return setupChoice{}, errors.New("password reset requires an existing installation")
			}
			passwordPrompt = "Choose a new owner password (at least 12 characters)"
		} else if resume {
			passwordPrompt = "Enter your existing owner password"
		}
		if port < 1 || port > 65535 {
			return setupChoice{}, errors.New("port must be between 1 and 65535")
		}
		step(out, 2, "Sign in to the workbench as owner.")
		if resume {
			field(out, "Resuming", absInstallation)
		}
		if err := runSetupPrompt(cmd, huh.NewInput().Title(passwordPrompt).EchoMode(huh.EchoModePassword).Value(&password)); err != nil {
			return setupChoice{}, fmt.Errorf("setup canceled: %w", err)
		}
		if !resume || resetOwner {
			var confirmation string
			if err := runSetupPrompt(cmd, huh.NewInput().Title("Confirm owner password").EchoMode(huh.EchoModePassword).Value(&confirmation)); err != nil {
				return setupChoice{}, fmt.Errorf("setup canceled: %w", err)
			}
			if password != confirmation {
				return setupChoice{}, errors.New("passwords do not match; no files were created")
			}
		}
		if err := installation.ValidateCredentials("owner", password); err != nil {
			return setupChoice{}, err
		}
		step(out, 3, "Check the locations and proposed address.")
		field(out, "Workspace", abs)
		field(out, "Installation", absInstallation)
		field(out, "Local address", installation.WorkbenchURL(port))
		field(out, "Account", "owner")
		if !resume {
			field(out, "Project files", "README.md, .gitignore")
			field(out, "Private files", "installation.json, .env, compose.yaml, Caddyfile")
			fmt.Fprintln(out, "Setup prepares the database and starts local services.")
		}
		prompt := "Create the workspace and start Tessera?"
		if resume {
			prompt = "Resume the existing installation?"
		}
		action := "Continue"
		if resetOwner {
			prompt = "Replace the owner password and sign out existing owner sessions?"
			action = "Reset password"
		}
		decision := "cancel"
		review := huh.NewSelect[string]().Title(prompt).Filtering(false).Options(
			huh.NewOption(action, "confirm"), huh.NewOption("Edit choices", "edit"), huh.NewOption("Cancel", "cancel")).Value(&decision)
		if err := runSetupPrompt(cmd, review); err != nil {
			return setupChoice{}, fmt.Errorf("setup canceled: %w", err)
		}
		if decision == "edit" {
			edit = true
			continue
		}
		if decision != "confirm" {
			fmt.Fprintln(out, "Canceled. No changes were made.")
			return setupChoice{}, nil
		}
		return setupChoice{directory: abs, password: password, resume: resume, port: port}, nil
	}
}
func runSetupPrompt(cmd *cobra.Command, field huh.Field) error {
	form := huh.NewForm(huh.NewGroup(field)).WithOutput(cmd.OutOrStdout())
	form.WithTheme(huh.ThemeFunc(func(dark bool) *huh.Styles {
		theme := huh.ThemeBase(dark)
		theme.Focused.Title = theme.Focused.Title.Bold(true)
		theme.Focused.FocusedButton = theme.Focused.FocusedButton.Underline(true).Bold(true)
		theme.Focused.SelectedOption = theme.Focused.SelectedOption.Bold(true)
		return theme
	}))
	if os.Getenv("TERM") == "dumb" {
		return field.RunAccessible(cmd.OutOrStdout(), os.Stdin)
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
	if err := requireSeparate(absWorkspace, absInstallation); err != nil {
		return err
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

func requireSeparate(workspace, installation string) error {
	for _, paths := range [][2]string{{workspace, installation}, {installation, workspace}} {
		rel, err := filepath.Rel(paths[0], paths[1])
		if err != nil {
			return fmt.Errorf("compare setup paths: %w", err)
		}
		if rel == "." || (rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator))) {
			return errors.New("workspace and installation directories must be separate")
		}
	}
	return nil
}
