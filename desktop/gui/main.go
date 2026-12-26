package main

import (
	"embed"
	"flag"
	"runtime"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/app"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/driver"
)

const version = "1.1.0-alpha.1"

// The build scripts copy the existing Android launcher icon verbatim.
//
//go:embed assets
var assets embed.FS

func windowPlatform(w fyne.Window) string {
	native, ok := w.(driver.NativeWindow)
	if !ok {
		return "Unknown"
	}
	platform := "Unknown"
	native.RunNative(func(c any) {
		switch c.(type) {
		case driver.WaylandWindowContext:
			platform = "Wayland"
		case driver.X11WindowContext:
			platform = "X11 / XWayland"
		case driver.WindowsWindowContext:
			platform = "Win32"
		}
	})
	return platform
}

func main() {
	demo := flag.Bool("demo", false, "show local demo data; no VPN operations")
	flag.Parse()
	a := app.NewWithID("io.mbox.desktop")
	a.Settings().SetTheme(mboxTheme{})
	if data, err := assets.ReadFile("assets/ic_launcher.png"); err == nil {
		a.SetIcon(fyne.NewStaticResource("ic_launcher.png", data))
	}
	var ctl Controller = platformController()
	if *demo {
		ctl = newDemoController()
	}
	w := a.NewWindow("MBox")
	if a.Icon() != nil {
		w.SetIcon(a.Icon())
	}
	w.Resize(fyne.NewSize(840, 700))
	ui := newDesktopUI(w, ctl, *demo)
	w.SetContent(ui.build())
	w.SetMainMenu(fyne.NewMainMenu(fyne.NewMenu("MBox",
		fyne.NewMenuItem("About", func() {
			dialog.ShowInformation("MBox Desktop", "MBox Desktop "+version+"\nOS: "+runtime.GOOS+"\nWindow backend: "+windowPlatform(w)+"\nFyne native renderer; no browser runtime.", w)
		}),
		fyne.NewMenuItemSeparator(),
		fyne.NewMenuItem("Quit interface", a.Quit),
	)))
	// The GUI never owns the VPN lifecycle. Quit and window close only stop UI.
	w.SetCloseIntercept(a.Quit)
	a.Lifecycle().SetOnStarted(ui.startPolling)
	a.Lifecycle().SetOnStopped(ui.stopPolling)
	w.ShowAndRun()
}
