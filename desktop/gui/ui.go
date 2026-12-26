package main

import (
	"image/color"
	"sync"
	"time"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/canvas"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/layout"
	"fyne.io/fyne/v2/theme"
	"fyne.io/fyne/v2/widget"
)

type desktopUI struct {
	window                                                                     fyne.Window
	controller                                                                 Controller
	demo                                                                       bool
	page                                                                       string
	history                                                                    []string
	content                                                                    *fyne.Container
	back                                                                       *widget.Button
	state                                                                      Snapshot
	statusErr                                                                  error
	busy, confirming                                                           bool
	notice                                                                     string
	stop                                                                       chan struct{}
	stopOnce                                                                   sync.Once
	homeStatus, homeProfile, homeTransport, homeUnits, homeMetrics, homeNotice *widget.Label
	primary, reconnect                                                         *widget.Button
}

func newDesktopUI(w fyne.Window, ctl Controller, demo bool) *desktopUI {
	ui := &desktopUI{window: w, controller: ctl, demo: demo, page: "home", state: Snapshot{State: "Checking service…"}, stop: make(chan struct{})}
	if demo {
		ui.state, ui.statusErr = ctl.Snapshot()
	}
	return ui
}

// A responsive, centred reading column rather than a sidebar squeezing every
// control against the edge. The vertical scroll still works in smaller windows.
type pageColumn struct{}

func (pageColumn) MinSize(objects []fyne.CanvasObject) fyne.Size {
	if len(objects) == 0 {
		return fyne.NewSize(0, 0)
	}
	size := objects[0].MinSize()
	return fyne.NewSize(size.Width+48, size.Height+48)
}
func (pageColumn) Layout(objects []fyne.CanvasObject, size fyne.Size) {
	if len(objects) == 0 {
		return
	}
	child := objects[0]
	width := min(float32(620), max(float32(0), size.Width-48))
	child.Move(fyne.NewPos((size.Width-width)/2, 24))
	child.Resize(fyne.NewSize(width, child.MinSize().Height))
}

func gap(h float32) fyne.CanvasObject {
	r := canvas.NewRectangle(color.Transparent)
	r.SetMinSize(fyne.NewSize(1, h))
	return r
}
func centered(s string, bold bool) *widget.Label {
	l := widget.NewLabelWithStyle(s, fyne.TextAlignCenter, fyne.TextStyle{Bold: bold})
	l.Wrapping = fyne.TextWrapWord
	return l
}
func wrapLabel(s string) *widget.Label {
	l := widget.NewLabel(s)
	l.Wrapping = fyne.TextWrapWord
	return l
}
func title(s string, size float32) fyne.CanvasObject {
	settings := fyne.CurrentApp().Settings()
	t := canvas.NewText(s, settings.Theme().Color(theme.ColorNameForeground, settings.ThemeVariant()))
	t.TextSize = size
	t.TextStyle.Bold = true
	t.Alignment = fyne.TextAlignCenter
	return t
}
func panel(objects ...fyne.CanvasObject) fyne.CanvasObject {
	settings := fyne.CurrentApp().Settings()
	th, v := settings.Theme(), settings.ThemeVariant()
	bg := canvas.NewRectangle(th.Color(theme.ColorNameButton, v))
	bg.CornerRadius = 16
	bg.StrokeColor = th.Color(theme.ColorNameInputBorder, v)
	bg.StrokeWidth = 1
	return container.NewStack(bg, container.NewPadded(container.NewVBox(objects...)))
}
func heading(name, subtitle string) fyne.CanvasObject {
	return container.NewVBox(title(name, 25), centered(subtitle, false), gap(8))
}
func (ui *desktopUI) build() fyne.CanvasObject {
	ui.back = widget.NewButtonWithIcon("Back", theme.NavigateBackIcon(), ui.goBack)
	header := container.NewHBox(ui.back, layout.NewSpacer(), widget.NewLabel(version))
	ui.content = container.NewStack()
	ui.showPage("home")
	return container.NewBorder(container.NewPadded(header), nil, nil, nil, ui.content)
}
func (ui *desktopUI) navigate(page string) {
	if page == ui.page {
		return
	}
	ui.history = append(ui.history, ui.page)
	ui.showPage(page)
}
func (ui *desktopUI) goBack() {
	if len(ui.history) == 0 {
		return
	}
	i := len(ui.history) - 1
	page := ui.history[i]
	ui.history = ui.history[:i]
	ui.showPage(page)
}
func (ui *desktopUI) showPage(page string) {
	ui.page = page
	var view fyne.CanvasObject
	switch page {
	case "profiles":
		view = ui.profilesPage()
	case "settings":
		view = ui.settingsPage()
	case "maintenance":
		view = ui.maintenancePage()
	case "transport":
		view = ui.transportPage()
	case "integration":
		view = ui.integrationPage()
	case "events":
		view = ui.eventsPage()
	case "guide":
		view = ui.guidePage()
	default:
		view = ui.homePage()
	}
	if len(ui.history) == 0 {
		ui.back.Hide()
	} else {
		ui.back.Show()
	}
	ui.content.Objects = []fyne.CanvasObject{container.NewVScroll(container.New(pageColumn{}, view))}
	ui.content.Refresh()
}

func (ui *desktopUI) homePage() fyne.CanvasObject {
	ui.homeStatus = centered("", true)
	ui.homeProfile = centered("", false)
	ui.homeTransport = centered("", false)
	ui.homeUnits = wrapLabel("")
	ui.homeMetrics = wrapLabel("")
	ui.homeNotice = wrapLabel("")
	ui.primary = widget.NewButton("Connect", func() {
		if ui.busy || ui.confirming {
			return
		}
		if !ui.mayStop() {
			ui.runAction(ui.controller.Connect)
			return
		}
		ui.confirming = true
		dialog.ShowConfirm("Disconnect VPN?", "This stops the VPN service, not just the interface.", func(yes bool) {
			ui.confirming = false
			if yes {
				ui.runAction(ui.controller.Disconnect)
			}
		}, ui.window)
	})
	ui.primary.Importance = widget.HighImportance
	ui.reconnect = widget.NewButton("Reconnect", func() { ui.runAction(ui.controller.Reconnect) })
	choose := widget.NewButton("Choose profile", func() { ui.navigate("profiles") })
	ui.updateHome()
	banner := "Experimental system VPN. Service state is not proof of tunnel readiness or leak protection."
	if ui.demo {
		banner = "DEMO MODE · Local example data only. No network connection is created."
	}
	return container.NewVBox(
		centered("P R I V A T E   C O N N E C T I O N", false), title("MBox", 42), centered("Your connection, under your control.", false), gap(18),
		panel(gap(4), ui.homeProfile, choose, gap(4), ui.homeStatus, ui.homeTransport, gap(4)),
		gap(8), ui.primary, ui.reconnect,
		container.NewGridWithColumns(2, widget.NewButton("Profiles & subscriptions", func() { ui.navigate("profiles") }), widget.NewButton("Settings", func() { ui.navigate("settings") })),
		gap(8), panel(ui.homeMetrics, ui.homeUnits),
		widget.NewButton("Events & diagnostics", func() { ui.navigate("events") }),
		centered(banner, false), ui.homeNotice, widget.NewButton("Refresh status", ui.refresh),
	)
}
func (ui *desktopUI) updateHome() {
	if ui.page != "home" || ui.homeStatus == nil {
		return
	}
	st := ui.state
	ui.homeStatus.SetText(valueOrDash(st.State))
	ui.homeProfile.SetText(valueOrDash(st.Profile) + "\n" + valueOrDash(st.Location))
	ui.homeTransport.SetText("Transport policy: " + valueOrDash(st.Transport) + "  ·  Maintenance: " + valueOrDash(st.Maintenance))
	ui.homeUnits.SetText("Core: " + valueOrDash(st.Core) + " | HEV: " + valueOrDash(st.HEV) + " | Guard: " + valueOrDash(st.Guard))
	ui.homeMetrics.SetText("Latency: " + valueOrDash(st.Latency) + "\nDownload: " + valueOrDash(st.Download) + "    Upload: " + valueOrDash(st.Upload))
	notice := ui.notice
	if ui.statusErr != nil {
		notice = ui.statusErr.Error()
	}
	if ui.busy {
		notice = "Request in progress…"
	}
	ui.homeNotice.SetText(notice)
	available := ui.controller.Available() && ui.statusErr == nil && !ui.busy
	// Exactly one primary button. In failed state, prefer stopping if the
	// independent guard is still running; do not silently reopen networking.
	mayStop := ui.mayStop()
	if mayStop {
		ui.primary.SetText("Disconnect")
	} else {
		ui.primary.SetText("Connect")
	}
	setEnabled(ui.primary, available && ((mayStop && st.Active != "deactivating") || (!mayStop && (st.Active == "inactive" || st.Active == "failed"))))
	setEnabled(ui.reconnect, available && st.Active == "active" && (ui.demo || st.Core == "active"))
}
func (ui *desktopUI) mayStop() bool {
	st := ui.state
	return st.Active == "active" || st.Active == "activating" || st.Active == "deactivating" || st.Guard == "active"
}
func setEnabled(b *widget.Button, yes bool) {
	if yes {
		b.Enable()
	} else {
		b.Disable()
	}
}

func (ui *desktopUI) profilesPage() fyne.CanvasObject {
	st := ui.state
	current := panel(centered("CURRENT CONNECTION", true), centered(valueOrDash(st.Profile)+"\n"+valueOrDash(st.Location), false))
	items := container.NewVBox()
	if ui.demo {
		for _, name := range []string{"Denmark · Cascade", "Kazakhstan", "Finland"} {
			name := name
			label := name
			if name == st.Location {
				label = "● " + label
			}
			btn := widget.NewButton(label, func() { ui.runAction(func() error { return ui.controller.SelectProfile(name) }) })
			items.Add(btn)
		}
	} else {
		items.Add(wrapLabel("The administrator-installed runtime configuration is used. Import, profile selection and subscription updates are not available in this build."))
	}
	return container.NewVBox(heading("Profiles & subscriptions", "Choose a saved connection or add a new one."), current, gap(8), panel(wrapLabel("Saved locations"), items))
}

func (ui *desktopUI) settingsPage() fyne.CanvasObject {
	item := func(name, description, page string) fyne.CanvasObject {
		return panel(widget.NewButton(name+"   ›", func() { ui.navigate(page) }), wrapLabel(description))
	}
	maintenance, transport := "Active by default · Passive on demand", "AUTO · QUIC only · HTTPS only"
	if ui.demo {
		maintenance = ui.state.Maintenance
		transport = ui.state.Transport
	}
	return container.NewVBox(heading("Settings", "Everything you need, in one place."),
		item("Connection maintenance", maintenance, "maintenance"),
		item("Transport selection", transport, "transport"),
		item("System integration", "Service, TUN and permissions", "integration"),
		item("Bug reporting", "Connection events and diagnostics", "events"),
		item("Getting started", "Explore the MBox screens", "guide"),
		panel(wrapLabel("Language and participation in testing: not implemented in this build.")),
	)
}
func (ui *desktopUI) maintenancePage() fyne.CanvasObject {
	group := widget.NewRadioGroup([]string{"Active", "Passive"}, nil)
	group.Required = true
	if ui.demo {
		group.SetSelected(ui.state.Maintenance)
		group.OnChanged = func(value string) { ui.demoSetting(func() error { return ui.controller.SetMaintenance(value) }) }
	} else {
		group.Disable()
	}
	return container.NewVBox(heading("Connection maintenance", "Choose how MBox maintains its connection."), panel(group, wrapLabel("Active · Keep-alive. Recommended for desktop.\nPassive · On demand. Useful on battery.")), ui.settingsNote())
}
func (ui *desktopUI) transportPage() fyne.CanvasObject {
	group := widget.NewRadioGroup([]string{"AUTO", "QUIC only", "HTTPS only"}, nil)
	group.Required = true
	if ui.demo {
		group.SetSelected(ui.state.Transport)
		group.OnChanged = func(value string) { ui.demoSetting(func() error { return ui.controller.SetTransport(value) }) }
	} else {
		group.Disable()
	}
	return container.NewVBox(heading("Transport selection", "Choose how MBox establishes its connection."), panel(group, wrapLabel("AUTO races available carriers. QUIC only and HTTPS only exclude the other carrier; the existing recovery policy is retained.")), ui.settingsNote())
}
func (ui *desktopUI) settingsNote() fyne.CanvasObject {
	if ui.demo {
		return centered("Demo settings are local and last only until the interface closes.", false)
	}
	return wrapLabel("Editing live settings requires a service API. On Linux, configure /etc/mbox-desktop/desktop.json while disconnected. Windows service integration is pending.")
}
func (ui *desktopUI) demoSetting(fn func() error) {
	if !ui.demo {
		return
	}
	// Demo operations are in-memory only, with no subprocess or network I/O.
	if err := fn(); err != nil {
		dialog.ShowError(err, ui.window)
		return
	}
	ui.state, ui.statusErr = ui.controller.Snapshot()
}
func (ui *desktopUI) integrationPage() fyne.CanvasObject {
	return container.NewVBox(heading("System integration", "MBox runs independently of this interface."), panel(wrapLabel("Linux: administrator-managed systemd service.\nWindows: service and TUN integration pending.\nClosing MBox GUI does not stop the VPN.\nAlways-on and live kill switch configuration are not available here.")))
}
func (ui *desktopUI) guidePage() fyne.CanvasObject {
	return container.NewVBox(heading("Getting started", "Your connection, under your control."), panel(wrapLabel("1. Select a saved profile.\n2. Connect explicitly.\n3. Close the window whenever you like.\n4. Reopen to check status or use Disconnect to stop the service.\n\nThis is a laboratory build, not a production VPN.")))
}
func (ui *desktopUI) eventsPage() fyne.CanvasObject {
	msg := "Use mbox logs or mbox logs --follow in the Linux terminal (journal access required). GUI event stream and export are pending."
	if ui.demo {
		msg = "DEMO MODE\nCORE: Process started (demo)\nMBD3: Session established (demo)"
	}
	return container.NewVBox(heading("Events & diagnostics", "Inspect connection events."), panel(wrapLabel(msg)))
}

// Only the Fyne UI thread touches busy, state and widgets. All subprocesses
// execute in a worker; no status polls overlap with mutating operations.
func (ui *desktopUI) refresh() {
	if !ui.confirming {
		ui.request(nil)
	}
}
func (ui *desktopUI) runAction(fn func() error) { ui.request(fn) }
func (ui *desktopUI) request(fn func() error) {
	select {
	case <-ui.stop:
		return
	default:
	}
	if ui.busy {
		return
	}
	if fn != nil && (!ui.controller.Available() || ui.statusErr != nil) {
		return
	}
	if ui.demo {
		if fn != nil {
			if err := fn(); err != nil {
				dialog.ShowError(err, ui.window)
				return
			}
		}
		ui.state, ui.statusErr = ui.controller.Snapshot()
		ui.notice = ""
		ui.showPage(ui.page)
		return
	}
	ui.busy = true
	ui.updateHome()
	go func() {
		var actionErr error
		if fn != nil {
			actionErr = fn()
		}
		st, err := ui.controller.Snapshot()
		select {
		case <-ui.stop:
			return
		default:
		}
		fyne.Do(func() {
			select {
			case <-ui.stop:
				return
			default:
			}
			ui.busy = false
			ui.statusErr = err
			if err != nil {
				st.State = "Service unavailable"
			}
			ui.state = st
			if fn != nil {
				if actionErr != nil {
					ui.notice = actionErr.Error()
					dialog.ShowError(actionErr, ui.window)
				} else {
					ui.notice = "Request accepted; check service status and actual connectivity."
				}
			}
			ui.updateHome()
		})
	}()
}
func (ui *desktopUI) startPolling() {
	if ui.demo {
		return
	}
	go func() {
		tick := time.NewTicker(3 * time.Second)
		defer tick.Stop()
		fyne.Do(ui.refresh)
		for {
			select {
			case <-ui.stop:
				return
			case <-tick.C:
				fyne.Do(ui.refresh)
			}
		}
	}()
}
func (ui *desktopUI) stopPolling() { ui.stopOnce.Do(func() { close(ui.stop) }) }
func valueOrDash(s string) string {
	if s == "" {
		return "—"
	}
	return s
}
