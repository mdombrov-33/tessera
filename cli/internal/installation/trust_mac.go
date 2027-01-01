package installation

import (
	"bytes"
	"context"
	"crypto/sha1"
	"crypto/x509"
	"encoding/pem"
	"encoding/xml"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

const security = "/usr/bin/security"

type securityCommand func(context.Context, ...string) ([]byte, error)

func installMacTrust(ctx context.Context, cert *x509.Certificate, path string, port int, run securityCommand) error {
	trusted, err := macBrowserTrust(ctx, cert, run)
	if err != nil {
		return err
	}
	if !trusted {
		keychain, err := defaultKeychain(ctx, run)
		if err != nil {
			return err
		}
		// Chromium ignores SSL trust rules containing a hostname policy string.
		if _, err := run(ctx, "add-trusted-cert", "-r", "trustRoot", "-p", "ssl", "-k", keychain, path); err != nil {
			return errors.New("could not update the default user keychain")
		}
		if trusted, err = macBrowserTrust(ctx, cert, run); err != nil || !trusted {
			return errors.New("could not confirm the macOS SSL trust policy")
		}
	}
	if _, err := run(ctx, "verify-cert", fmt.Sprintf("https://localhost:%d", port)); err != nil {
		return errors.New("macOS could not verify the live Tessera certificate")
	}
	return nil
}

func macSecurity(ctx context.Context, args ...string) ([]byte, error) {
	return exec.CommandContext(ctx, security, args...).CombinedOutput()
}

func defaultKeychain(ctx context.Context, run securityCommand) (string, error) {
	result, err := run(ctx, "default-keychain", "-d", "user")
	if err != nil {
		return "", errors.New("could not find the default user keychain")
	}
	keychain := strings.Trim(strings.TrimSpace(string(result)), `"`)
	if !filepath.IsAbs(keychain) {
		return "", errors.New("invalid default user keychain path")
	}
	return keychain, nil
}

// Apple indexes trust settings by SHA-1. Require the exact DER in the
// default keychain before accepting or migrating an existing record.
func macBrowserTrust(ctx context.Context, cert *x509.Certificate, run securityCommand) (bool, error) {
	keychain, err := defaultKeychain(ctx, run)
	if err != nil {
		return false, err
	}
	id := fmt.Sprintf("%X", sha1.Sum(cert.Raw))
	admin, err := macTrustSettings(ctx, run, id, "-d")
	if err != nil {
		return false, err
	}
	if admin != nil {
		return false, errors.New("administrator trust settings require manual review in Keychain Access")
	}
	settings, err := macTrustSettings(ctx, run, id)
	if err != nil || settings == nil {
		return false, err
	}
	args := []string{"find-certificate", "-a", "-p"}
	if !cert.IsCA {
		args = append(args, "-c", "localhost")
	}
	certs, err := run(ctx, append(args, keychain)...)
	if err != nil {
		return false, errors.New("could not verify the certificate in the default keychain")
	}
	for {
		block, rest := pem.Decode(certs)
		if block == nil {
			return false, errors.New("the trust record does not match the default keychain certificate")
		}
		if block.Type == "CERTIFICATE" && bytes.Equal(block.Bytes, cert.Raw) {
			break
		}
		certs = rest
	}
	trusted, err := macSSLPolicy(settings)
	if cert.IsCA && !trusted && err == nil {
		return false, errors.New("existing CA trust settings require manual review in Keychain Access")
	}
	return trusted, err
}

func macTrustSettings(ctx context.Context, run securityCommand, id string, domain ...string) ([]byte, error) {
	dir, err := os.MkdirTemp("", "tessera-trust-")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(dir)
	path := filepath.Join(dir, "trust.plist")
	args := append([]string{"trust-settings-export"}, domain...)
	result, err := run(ctx, append(args, path)...)
	if err != nil {
		if strings.TrimSpace(string(result)) == "SecTrustSettingsCreateExternalRepresentation: No Trust Settings were found." {
			return nil, nil
		}
		return nil, errors.New("could not inspect macOS trust settings")
	}
	keys, err := exec.CommandContext(ctx, "/usr/bin/plutil", "-extract", "trustList", "raw", "-expect", "dictionary", "-o", "-", path).Output()
	if err != nil {
		return nil, errors.New("invalid macOS trust list")
	}
	for _, key := range strings.Fields(string(keys)) {
		if key == id {
			settings, err := exec.CommandContext(ctx, "/usr/bin/plutil", "-extract", "trustList."+id+".trustSettings", "xml1", "-expect", "array", "-o", "-", path).Output()
			if err != nil {
				return nil, errors.New("could not read the certificate trust policy")
			}
			return settings, nil
		}
	}
	return nil, nil
}

// security replaces the entire record. Only the previous Tessera SSL rule
// can be migrated. Leave explicit denials and any other constraints intact.
func macSSLPolicy(data []byte) (bool, error) {
	var plist struct {
		Rules []struct {
			Fields []struct {
				XMLName xml.Name
				Value   string `xml:",chardata"`
			} `xml:",any"`
		} `xml:"array>dict"`
	}
	conflict := errors.New("existing certificate trust settings require manual review in Keychain Access")
	if xml.Unmarshal(data, &plist) != nil || len(plist.Rules) != 1 {
		return false, conflict
	}
	fields := plist.Rules[0].Fields
	if len(fields)%2 != 0 {
		return false, conflict
	}
	policy, scoped := false, false
	for i := 0; i < len(fields); i += 2 {
		key, value := fields[i], fields[i+1]
		if key.XMLName.Local != "key" {
			return false, conflict
		}
		switch key.Value {
		case "kSecTrustSettingsPolicy":
			// DER OID 1.2.840.113635.100.1.3 (Apple SSL).
			policy = value.XMLName.Local == "data" && strings.TrimSpace(value.Value) == "KoZIhvdjZAED"
		case "kSecTrustSettingsPolicyName":
			if value.XMLName.Local != "string" || value.Value != "sslServer" {
				return false, conflict
			}
		case "kSecTrustSettingsPolicyString":
			if value.XMLName.Local != "string" || value.Value != "localhost" {
				return false, conflict
			}
			scoped = true
		case "kSecTrustSettingsResult":
			if value.XMLName.Local != "integer" || value.Value != "1" {
				return false, conflict
			}
		default:
			return false, conflict
		}
	}
	if !policy {
		return false, conflict
	}
	return !scoped, nil
}
