package commands

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/http/cookiejar"
	"os"
	"path/filepath"
	"strings"

	"github.com/google/uuid"
	"github.com/mdombrov-33/tessera/cli/internal/api"
	"github.com/mdombrov-33/tessera/cli/internal/installation"
	"github.com/mdombrov-33/tessera/cli/internal/setup"
	"io"
)

type connection struct {
	Request      api.ConnectionRequest `json:"request"`
	Token        string                `json:"token"`
	Workspace    string                `json:"workspace"`
	Origin       string                `json:"origin"`
	Installation string                `json:"installation"`
	Automatic    bool                  `json:"automatic"`
	Plan         setup.Plan            `json:"plan"`
}

var errWorkbench = errors.New("could not reach the local installation")

type ownerSession struct {
	client *api.ClientWithResponses
	csrf   string
}

func login(ctx context.Context, directory, origin, password string) (*ownerSession, error) {
	client, err := installation.Client(directory)
	if err != nil {
		return nil, err
	}
	client.Jar, err = cookiejar.New(nil)
	if err != nil {
		return nil, err
	}
	apiClient, err := api.NewClientWithResponses(origin, api.WithHTTPClient(client), api.WithRequestEditorFn(func(_ context.Context, r *http.Request) error {
		r.Header.Set("Origin", origin)
		return nil
	}))
	if err != nil {
		return nil, err
	}
	username := "owner"
	if installation.Standalone(directory) {
		username = "tessera-local"
		password, err = installation.Grant(directory)
		if err != nil {
			return nil, err
		}
	}
	response, err := apiClient.SignInWithResponse(ctx, api.LoginRequest{Username: username, Password: password})
	if err != nil {
		return nil, errWorkbench
	}
	if response.JSON200 == nil {
		if username == "tessera-local" {
			return nil, errors.New("local sign-in was rejected; check tessera doctor and retry shortly")
		}
		return nil, errors.New("could not sign in to the local workbench; check the owner password and installation")
	}
	return &ownerSession{apiClient, response.JSON200.CsrfToken}, nil
}

func (c connection) verifyOrStart(ctx context.Context, out io.Writer, restart bool) error {
	err := c.verify(ctx)
	if !restart || !errors.Is(err, errWorkbench) {
		return err
	}
	fmt.Fprintln(out, "Starting Tessera to verify the existing connection…")
	if _, err := installation.Up(ctx, c.Installation); err != nil {
		return err
	}
	return c.verify(ctx)
}

func (c connection) verify(ctx context.Context) error {
	client, err := installation.Client(c.Installation)
	if err != nil {
		return err
	}
	apiClient, err := api.NewClientWithResponses(c.Origin, api.WithHTTPClient(client))
	if err != nil {
		return err
	}
	response, err := apiClient.CheckConnectionWithResponse(ctx, c.Request.ProjectId.String(), c.Request.EnvironmentId.String(), func(_ context.Context, r *http.Request) error {
		r.Header.Set("Authorization", "Bearer "+c.Token)
		return nil
	})
	if err != nil {
		return errWorkbench
	}
	if response.JSON200 == nil || response.JSON200.Id != c.Request.ProjectId.String() {
		return errors.New("the connection was rejected; check the project, environment and credential")
	}
	return nil
}

func (s *ownerSession) authorize(_ context.Context, r *http.Request) error {
	r.Header.Set("X-CSRF-Token", s.csrf)
	return nil
}

func (s *ownerSession) logout(ctx context.Context) {
	_, _ = s.client.SignOutWithResponse(ctx, s.authorize)
}

func (s *ownerSession) projects(ctx context.Context) ([]api.AccessibleProjectResponse, error) {
	response, err := s.client.ListProjectsWithResponse(ctx)
	if err != nil || response.JSON200 == nil {
		return nil, errors.New("could not load authorized projects")
	}
	if response.HTTPResponse.Header.Get("Tessera-Connection-Version") != "1" {
		return nil, errors.New("this installation lacks app connections; select a matching installation with --installation-dir")
	}
	return *response.JSON200, nil
}

func destination(projects []api.AccessibleProjectResponse, opts appOptions, name string) (api.ConnectionRequest, error) {
	request := api.ConnectionRequest{ProjectId: uuid.New(), EnvironmentId: uuid.New(), CredentialId: uuid.New(), ProjectName: name, EnvironmentName: "Development", CreateProject: true, CreateEnvironment: true, CaptureContent: opts.capture}
	if opts.project != "" {
		request.ProjectName = opts.project
	}
	if opts.environment != "" {
		request.EnvironmentName = opts.environment
	}
	for _, project := range projects {
		if project.Id != opts.project {
			continue
		}
		id, err := uuid.Parse(project.Id)
		if err != nil {
			return request, err
		}
		request.ProjectId = id
		request.ProjectName = project.Name
		request.CreateProject = false
		for _, environment := range project.Environments {
			if environment.Id != opts.environment {
				continue
			}
			id, err := uuid.Parse(environment.Id)
			if err != nil {
				return request, err
			}
			request.EnvironmentId = id
			request.EnvironmentName = environment.Name
			request.CreateEnvironment = false
		}
	}
	if _, err := uuid.Parse(opts.project); err == nil && request.CreateProject {
		return request, errors.New("project is unavailable")
	}
	if _, err := uuid.Parse(opts.environment); err == nil && request.CreateEnvironment {
		return request, errors.New("environment is unavailable in this project")
	}
	request.ProjectName = strings.TrimSpace(request.ProjectName)
	request.EnvironmentName = strings.TrimSpace(request.EnvironmentName)
	if request.ProjectName == "" || request.EnvironmentName == "" || strings.ContainsAny(request.ProjectName+request.EnvironmentName, "\n\r\t\x1b") {
		return request, errors.New("project and environment names are required")
	}
	return request, nil
}

func privateFile(directory, workspace string) string {
	return filepath.Join(directory, "connections", fmt.Sprintf("%x.json", sha256.Sum256([]byte(workspace))))
}

func (c connection) scope() string {
	return c.Origin + "/projects/" + c.Request.ProjectId.String() + "/environments/" + c.Request.EnvironmentId.String()
}

func readConnection(directory, workspace string) (connection, error) {
	var c connection
	path := privateFile(directory, workspace)
	info, err := os.Lstat(path)
	if err != nil {
		return c, err
	}
	if !info.Mode().IsRegular() || info.Size() > 16384 || !installation.Private(path, info) {
		return c, errors.New("unsafe private connection file")
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return c, err
	}
	if json.Unmarshal(raw, &c) != nil || c.Workspace != workspace || c.Installation != directory || c.Token == "" || c.Request.TokenHash != fmt.Sprintf("%x", sha256.Sum256([]byte(c.Token))) {
		return c, errors.New("invalid private connection record")
	}
	_, port, err := installation.Existing(directory)
	if err != nil || c.Origin != installation.WorkbenchURL(port) {
		return c, errors.New("connection does not match this installation")
	}
	return c, nil
}

func replacePlan(previous, approved connection) error {
	current, err := readConnection(previous.Installation, previous.Workspace)
	if err != nil || current != previous {
		return errors.New("connection changed during review; retry setup")
	}
	return saveConnection(approved, true)
}

func saveConnection(c connection, replace bool) error {
	path := privateFile(c.Installation, c.Workspace)
	if err := os.MkdirAll(filepath.Dir(path), 0700); err != nil {
		return err
	}
	info, err := os.Lstat(filepath.Dir(path))
	if err != nil || !info.IsDir() || !installation.Private(filepath.Dir(path), info) {
		return errors.New("unsafe connection storage directory")
	}
	raw, err := json.Marshal(c)
	if err != nil {
		return err
	}
	file, err := os.CreateTemp(filepath.Dir(path), ".pending-*")
	if err != nil {
		return err
	}
	defer os.Remove(file.Name())
	_, err = file.Write(raw)
	if err = errors.Join(err, file.Close()); err != nil {
		return err
	}
	if replace {
		return os.Rename(file.Name(), path)
	}
	return os.Link(file.Name(), path)
}

func newConnection(directory, workspace, origin string, request api.ConnectionRequest, plan setup.Plan) (connection, error) {
	secret := make([]byte, 32)
	if _, err := rand.Read(secret); err != nil {
		return connection{}, err
	}
	token := hex.EncodeToString(secret)
	request.TokenHash = fmt.Sprintf("%x", sha256.Sum256([]byte(token)))
	c := connection{request, token, workspace, origin, directory, plan.Bun || plan.TypeScriptEntry != "", plan}
	if err := saveConnection(c, false); err != nil {
		return connection{}, err
	}
	return c, nil
}
