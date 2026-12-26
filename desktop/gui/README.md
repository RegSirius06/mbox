# MBox Desktop GUI — 1.1.0-alpha.1

One native Go GUI for Linux and Windows (Fyne v2.8.4). This replaces the earlier
GUI preview patch. No changes to the protocol, Android, Origin or Relay. The
GUI is a separate Go module so the headless CLI and core do not acquire a
CGO/Fyne dependency. Do not treat this as a release or a proven VPN.

## Linux

Build with Go, GCC, pkg-config, OpenGL, X11 **and** Wayland development files.
On Arch, for example:

```sh
sudo pacman -S --needed base-devel go pkgconf libglvnd mesa libx11 libxrandr libxi libxcursor libxinerama libxxf86vm wayland libxkbcommon
bash desktop/tools/build-gui-linux.sh "$HOME/mbox-gui-build"
"$HOME/mbox-gui-build/mbox-gui" --demo
```

Ubuntu/Debian equivalents include `build-essential`, `pkg-config`, `libgl1-mesa-dev`,
`xorg-dev`, `libwayland-dev` and `libxkbcommon-dev`. Use a supported Go toolchain.
The script embeds the unchanged Android launcher PNG and builds both GLFW
backends. The first dependency resolution needs network access. Review and
commit the generated `go.mod` and `go.sum`; no icon copy needs to be committed.
The PNG is embedded as an application/window icon, not yet as an Explorer icon
resource or installed desktop entry.

Fyne 2.8.4 uses GLFW 3.4 + OpenGL (GLES on applicable builds), not a WebView.
On Linux the pinned GLFW binding supports both Wayland and X11 in one build.
Fyne may choose XWayland as a decoration workaround. Test the actual selected
backend via MBox > About, rather than assuming it from `$XDG_SESSION_TYPE`:

```sh
FYNE_PLATFORM=wayland "$HOME/mbox-gui-build/mbox-gui" --demo
FYNE_PLATFORM=x11 "$HOME/mbox-gui-build/mbox-gui" --demo
```

The X11 override requires an X server (or XWayland); Wayland requires an active
Wayland compositor. Neither override is forced by the application.

## Linux service integration

Without `--demo`, the GUI calls the existing installed `/usr/local/bin/mbox`
CLI, with fixed arguments, no shell and no root GUI. The existing lab installer
installs this executable. Status is read via `mbox status --json` every three
seconds; subprocesses run outside the UI thread, one request at a time.
Connect/disconnect/reconnect use exactly the existing CLI operations. Closing
the GUI does not issue a disconnect command. A status of active means the unit
is running, not that the VPN authenticated or traffic is safe.

Use the existing system VPN only in a disposable VM with a local console and
snapshot (see `desktop/README.md`). The CLI uses `sudo -n`; a graphical session
may have no valid sudo ticket even if a terminal does. Use the existing narrowly
scoped lab sudoers policy documented there, only if the administrator explicitly
chooses to. Never run the GUI with sudo; no permissions are granted by this patch.
Profile/subscription import, transport editing, actual traffic/latency statistics,
localization, journal GUI, tray, and updates are not implemented. Unsupported
operations are not simulated in live mode. `--demo` uses only in-memory data. The centered home screen has one primary
Connect/Disconnect button and separate Reconnect. Back returns to the preceding
screen, including Settings subpages. Maintenance (Active/Passive) and transport
(AUTO/QUIC only/HTTPS only) are interactive in the demo; changes are reflected
on Home and do not persist or perform real networking. Live settings controls
are intentionally disabled until the service settings API exists.

## Windows

Install Go and a matching native GCC (e.g. MSYS2 UCRT64 MinGW-w64 GCC on x64,
with its bin directory on PATH). From the repository root in PowerShell:

```powershell
.\desktop\tools\build-gui-windows.ps1 "$HOME\mbox-gui-build"
& "$HOME\mbox-gui-build\mbox-gui.exe" --demo
```

The same GUI code uses Win32. The Windows backend intentionally returns
unavailable in live mode until Windows service/TUN/routing and local authenticated
control are implemented; no Linux commands or fake live connection are used.
To inventory the frozen core's Windows compile blockers, on a Go-equipped host
with Bash run `bash desktop/tools/check-windows-core.sh`. This checks the client
and native-quic separately, does not alter source, and does not launch anything.
The Windows GUI is a preview, not a Windows VPN implementation.

## Acceptance after v1.0.0

- Build on Windows and Linux with the selected pinned Fyne release.
- Hyprland native Wayland, Hyprland XWayland, Plasma Wayland, Plasma X11,
  GNOME Wayland, XFCE X11: start, render, resize, keyboard/clipboard, scale
  100/150/200%, light/dark, close/reopen, GPU and software-rendering behavior.
- On Windows 10/11: same preview, window scaling, closing and reopening.
- Check idle RSS/CPU and hidden/minimized resource use rather than assume it.
- On the isolated Linux VPN VM, verify CLI/TUI/GUI report consistent service
  state; connect explicitly, close the GUI, check core PID and real traffic,
  then reopen and disconnect explicitly. Check authorization failures.
- Windows service, Wintun, firewall, authenticated IPC and full Android feature
  parity remain acceptance blockers for a stable desktop release.

Portable controller tests (no Fyne/CGO needed, run inside `desktop/gui`):

```sh
go test -race controller.go controller_test.go backend_linux.go
go vet controller.go controller_test.go backend_linux.go
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go test -c -o /tmp/mbox-gui-controller.test.exe controller.go controller_test.go backend_windows.go
```

With Fyne dependencies installed also run `go test ./...` and `go vet ./...`
on each target host. Compiling a Windows test binary is not running its tests.
