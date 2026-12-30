// SendWing portable Windows launcher. The embedded tree contains only the
// reviewed app, pinned Python runtime, licenses and locally bundled libraries.
package main

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

//go:embed payload.zip
var payload []byte

func unpack(dest string) error {
	z, err := zip.NewReader(bytes.NewReader(payload), int64(len(payload)))
	if err != nil {
		return err
	}
	for _, entry := range z.File {
		if !filepath.IsLocal(entry.Name) || !entry.Mode().IsRegular() {
			return fmt.Errorf("invalid file in app archive")
		}
		name := filepath.Join(dest, filepath.FromSlash(entry.Name))
		if err := os.MkdirAll(filepath.Dir(name), 0700); err != nil {
			return err
		}
		src, err := entry.Open()
		if err != nil {
			return err
		}
		out, err := os.OpenFile(name, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		if err != nil {
			src.Close()
			return err
		}
		_, copyErr := io.Copy(out, src)
		src.Close()
		closeErr := out.Close()
		if copyErr != nil {
			return copyErr
		}
		if closeErr != nil {
			return closeErr
		}
	}
	return nil
}

func run(test bool) error {
	dir, err := os.MkdirTemp("", "SendWing-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(dir)
	if err = unpack(dir); err != nil {
		return err
	}
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	args := []string{"-I", "-B", "-X", "utf8", filepath.Join(dir, "app", "start.py"), "--portable", exe}
	if test {
		args = append(args, "--self-test")
	}
	cmd := exec.Command(filepath.Join(dir, "runtime", "python.exe"), args...)
	cmd.Dir = dir
	const createNoWindow = 0x08000000
	cmd.SysProcAttr = &syscall.SysProcAttr{CreationFlags: createNoWindow}
	// The normal app never writes its private browser URL to a log.
	if test {
		cmd.Stdout = os.Stdout
		cmd.Stderr = os.Stderr
	}
	return cmd.Run()
}

func main() {
	test := len(os.Args) == 2 && os.Args[1] == "--self-test"
	if err := run(test); err != nil {
		if test {
			fmt.Fprintln(os.Stderr, err)
		} else {
			msg := "프로그램을 시작하거나 실행하는 중 문제가 발생했습니다.\n개인 폴더에서 다시 실행하고, 문제가 계속되면 최신 릴리스를 다시 받으세요.\n\n" + strings.ReplaceAll(err.Error(), "\x00", "")
			title, _ := syscall.UTF16PtrFromString("SendWing")
			body, _ := syscall.UTF16PtrFromString(msg)
			syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), 0x10)
		}
		os.Exit(1)
	}
}
