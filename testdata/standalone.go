// A native release fixture that exercises the process boundary on every host.
package main

import (
	"fmt"
	"io"
	"os"
)

func main() {
	fmt.Printf("%q ", os.Args[1:])
	io.Copy(os.Stdout, os.Stdin)
	os.Exit(23)
}
