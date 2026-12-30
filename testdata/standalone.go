// A native release fixture that exercises the process boundary on every host.
package main

import (
	"fmt"
	"io"
	"os"
	"time"
)

func main() {
	if len(os.Args) == 2 && os.Args[1] == "init" {
		f, err := os.OpenFile("workspace", os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
		if err != nil {
			os.Exit(42)
		}
		f.Close()
		time.Sleep(350 * time.Millisecond)
		os.Remove("workspace")
	}
	fmt.Printf("%q ", os.Args[1:])
	io.Copy(os.Stdout, os.Stdin)
	os.Exit(23)
}
