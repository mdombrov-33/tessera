package installation

import (
	"context"
	"crypto/sha1"
	"crypto/sha256"
	"crypto/tls"
	"encoding/pem"
	"errors"
	"fmt"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

func TestMacBrowserTrustPolicy(t *testing.T) {
	if runtime.GOOS != "darwin" {
		t.Skip("uses macOS plutil")
	}
	dir, err := createNative(filepath.Join(t.TempDir(), "installation"), t.TempDir(), 9443)
	if err != nil {
		t.Fatal(err)
	}
	data, err := os.ReadFile(filepath.Join(dir, localCAFile))
	if err != nil {
		t.Fatal(err)
	}
	leaf, err := installationCertificate(dir, data)
	if err != nil {
		t.Fatal(err)
	}
	const ssl = "<key>kSecTrustSettingsPolicy</key><data>KoZIhvdjZAED</data><key>kSecTrustSettingsPolicyName</key><string>sslServer</string>"
	const host = "<key>kSecTrustSettingsPolicyString</key><string>localhost</string>"
	const deny = "<key>kSecTrustSettingsResult</key><integer>3</integer>"
	for _, test := range []struct {
		name, settings   string
		trusted, blocked bool
	}{
		{"first approval", "", false, false},
		{"scoped", ssl + host, false, false},
		{"unrestricted", ssl, true, false},
		{"denied", ssl + deny, false, true},
		{"mixed", ssl + host + "</dict><dict>" + deny, false, true},
		{"other policy", "<key>kSecTrustSettingsPolicyName</key><string>codeSign</string>", false, true},
		{"admin denial", ssl + deny, false, true},
	} {
		t.Run(test.name, func(t *testing.T) {
			writes := 0
			settings := test.settings
			run := func(ctx context.Context, args ...string) ([]byte, error) {
				switch args[0] {
				case "default-keychain":
					return []byte(`"/fixture.keychain-db"`), nil
				case "find-certificate":
					return data, nil
				case "trust-settings-export":
					admin := args[1] == "-d"
					if settings == "" || admin != (test.name == "admin denial") {
						return []byte("SecTrustSettingsCreateExternalRepresentation: No Trust Settings were found."), errors.New("exit status 1")
					}
					plist := fmt.Sprintf(`<plist version="1.0"><dict><key>trustList</key><dict><key>%X</key><dict><key>trustSettings</key><array><dict>%s</dict></array></dict></dict></dict></plist>`, sha1.Sum(leaf.Raw), settings)
					return nil, os.WriteFile(args[len(args)-1], []byte(plist), 0600)
				case "add-trusted-cert":
					writes++
					if strings.Join(args, " ") != "add-trusted-cert -r trustRoot -p ssl -k /fixture.keychain-db certificate.crt" {
						t.Fatalf("unexpected trust scope %v", args)
					}
					settings = ssl
					return nil, nil
				case "verify-cert":
					return nil, nil
				default:
					t.Fatalf("unexpected operation %s", args[0])
					return nil, nil
				}
			}
			trusted, err := macBrowserTrust(t.Context(), leaf, run)
			if trusted != test.trusted || (err != nil) != test.blocked {
				t.Fatalf("trust %v, error %v", trusted, err)
			}
			err = installMacTrust(t.Context(), leaf, "certificate.crt", 9443, run)
			wantWrites := 0
			if !test.trusted && !test.blocked {
				wantWrites = 1
			}
			if (err != nil) != test.blocked || writes != wantWrites {
				t.Fatalf("writes %d, error %v", writes, err)
			}
		})
	}
}

func TestBrowserTrustBindsConsentToCertificate(t *testing.T) {
	if os.PathSeparator != '/' {
		t.Skip("standalone installation requires Unix permissions")
	}
	dir, err := createNative(filepath.Join(t.TempDir(), "installation"), t.TempDir(), 9443)
	if err != nil {
		t.Fatal(err)
	}
	review, err := ReviewBrowserTrust(dir, 9443)
	if err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, localCAFile)
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	block, _ := pem.Decode(data)
	if review.Path != path || review.Store == "" || review.Fingerprint != fmt.Sprintf("%X", sha256.Sum256(block.Bytes)) {
		t.Fatal("missing trust destination")
	}
	if runtime.GOOS == "darwin" && (!strings.Contains(review.Scope, "SSL") || !strings.Contains(review.Scope, "localhost")) {
		t.Fatal("missing macOS SSL policy disclosure")
	}
	if err := os.WriteFile(path, []byte("changed"), 0600); err != nil {
		t.Fatal(err)
	}
	if err := review.Approve(t.Context()); err == nil || !strings.Contains(err.Error(), "certificate changed") {
		t.Fatalf("expected rejection before updating trust, got %v", err)
	}
}

func TestBrowserEndpointRequiresExactStandaloneLeaf(t *testing.T) {
	if os.PathSeparator != '/' {
		t.Skip("standalone installation requires Unix permissions")
	}
	dir, err := createNative(filepath.Join(t.TempDir(), "installation"), t.TempDir(), 9443)
	if err != nil {
		t.Fatal(err)
	}
	cert, err := tls.LoadX509KeyPair(filepath.Join(dir, localCAFile), filepath.Join(dir, "server.key"))
	if err != nil {
		t.Fatal(err)
	}
	for _, test := range []struct {
		name  string
		chain [][]byte
		want  bool
	}{
		{"exact", cert.Certificate, true},
		{"extra certificate", [][]byte{cert.Certificate[0], cert.Certificate[0]}, false},
	} {
		t.Run(test.name, func(t *testing.T) {
			server := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				w.WriteHeader(http.StatusOK)
			}))
			served := cert
			served.Certificate = test.chain
			server.TLS = &tls.Config{Certificates: []tls.Certificate{served}}
			server.StartTLS()
			defer server.Close()
			port := server.Listener.Addr().(*net.TCPAddr).Port
			if VerifyBrowserEndpoint(t.Context(), dir, port) != test.want {
				t.Fatalf("expected endpoint verification %v", test.want)
			}
		})
	}
}
