//go:build linux

package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/signal"
	"strings"
	"syscall"
	"time"
)

// Native terminal palette, never hard-code RGB foreground/background.
// This works with the local terminal's palette even on a remote SSH host.
func accent(s string, enabled bool) string {
	if !enabled {
		return s
	}
	return "\x1b[36m" + s + "\x1b[39m"
}
func safeText(s string) string {
	return strings.Map(func(r rune) rune {
		if r < 32 || r == 127 || r >= 128 && r <= 159 {
			return ' '
		}
		return r
	}, s)
}
func action(key byte) string {
	switch key {
	case 'q', 3:
		return "quit"
	case 'c':
		return "connect"
	case 'd':
		return "disconnect"
	case 'r':
		return "reconnect"
	case '1':
		return "home"
	case '2':
		return "profiles"
	case '3':
		return "settings"
	case '?':
		return "help"
	}
	return ""
}
func stty(tty *os.File, args ...string) ([]byte, error) {
	c := exec.Command("stty", args...)
	c.Stdin = tty
	return c.Output()
}
func render(w io.Writer, st state, page, msg string, color bool, config string, ru bool) {
	tr := func(en, r string) string {
		if ru {
			return r
		}
		return en
	}
	fmt.Fprint(w, "\x1b[H\x1b[2J")
	fmt.Fprintf(w, "%s  %s\n%s\n\n", accent("MBox", color), version, tr("Your connection, under your control.", "Твоё соединение под твоим контролем."))
	fmt.Fprintln(w, tr("[1] Home  [2] Profiles  [3] Settings  [?] Help", "[1] Главная  [2] Профили  [3] Настройки  [?] Справка"))
	fmt.Fprintln(w, "────────────────────────────────────────")
	switch page {
	case "profiles":
		fmt.Fprintln(w, tr("Profiles & subscriptions", "Профили и подписки"))
		fmt.Fprintln(w, tr("Administrator-installed runtime config:", "Runtime-конфиг администратора:"))
		fmt.Fprintln(w, safeText(config))
		fmt.Fprintln(w, tr("Import, refresh and selection: not implemented.", "Импорт, обновление и выбор: ещё не реализованы."))
	case "settings":
		fmt.Fprintln(w, tr("Settings", "Настройки"))
		fmt.Fprintln(w, tr("Default: AUTO / Active", "По умолчанию: AUTO / Active"))
		fmt.Fprintln(w, tr("Modes configured in /etc/mbox-desktop/desktop.json.", "Режимы: /etc/mbox-desktop/desktop.json."))
		fmt.Fprintln(w, tr("Live settings controls pending; apply via explicit disconnect/start.", "Настройки из TUI пока недоступны; применять через отключение/запуск."))
	case "help":
		fmt.Fprintln(w, tr("c start • d stop • q exit UI", "c запуск • d остановка • q выход"))
		fmt.Fprintln(w, tr("Closing TUI does not stop the service.", "Закрытие TUI не останавливает службу."))
		fmt.Fprintln(w, "mbox status --json   mbox logs --follow")
	default:
		fmt.Fprintf(w, "%s: %s (%s)\n", tr("Service", "Служба"), accent(safeText(st.Active), color), safeText(st.Sub))
		fmt.Fprintln(w, tr("Experimental TUN • lab only", "Экспериментальный TUN • только лаборатория"))
		fmt.Fprintf(w, "Core: %s | HEV: %s | Guard: %s\n", safeText(st.Core), safeText(st.HEV), safeText(st.Guard))
		fmt.Fprintln(w, tr("Service running is not proof of tunnel readiness.", "Работа службы не подтверждает готовность туннеля."))
	}
	fmt.Fprintln(w, "\n────────────────────────────────────────")
	fmt.Fprintln(w, tr("[c] Connect  [d] Disconnect  [r] Reconnect  [q] Quit", "[c] Подключить  [d] Отключить  [r] Реконнект  [q] Выход"))
	if msg != "" {
		fmt.Fprintln(w, safeText(msg))
	}
}
func tui(s service, config string) error {
	if os.Getenv("TERM") == "dumb" || os.Getenv("TERM") == "" {
		return errors.New("interactive terminal required; use mbox status")
	}
	tty, err := os.OpenFile("/dev/tty", os.O_RDWR, 0)
	if err != nil {
		return errors.New("interactive terminal required; use CLI commands")
	}
	defer tty.Close()
	orig, err := stty(tty, "-g")
	if err != nil {
		return err
	}
	sig := make(chan os.Signal, 1)
	signal.Notify(sig, os.Interrupt, syscall.SIGTERM, syscall.SIGHUP, syscall.SIGWINCH, syscall.SIGTSTP)
	defer signal.Stop(sig)
	if _, err = stty(tty, "-icanon", "-echo", "min", "1", "time", "0"); err != nil {
		return err
	}
	defer func() {
		_, _ = stty(tty, strings.TrimSpace(string(orig)))
		fmt.Fprint(tty, "\x1b[0m\x1b[?2004l\x1b[?25h\x1b[?1049l")
	}()
	fmt.Fprint(tty, "\x1b[?1049h\x1b[?25l\x1b[?2004h")
	keys := make(chan byte, 1)
	eof := make(chan struct{})
	done := make(chan struct{})
	defer close(done)
	go func() {
		defer close(eof)
		var b [1]byte
		var decoder keyDecoder
		for {
			if _, e := tty.Read(b[:]); e != nil {
				return
			}
			if !decoder.accept(b[0]) {
				continue
			}
			select {
			case keys <- b[0]:
			case <-done:
				return
			}
		}
	}()
	tick := time.NewTicker(2 * time.Second)
	defer tick.Stop()
	_, noColor := os.LookupEnv("NO_COLOR")
	color := !noColor
	lang := os.Getenv("LC_ALL")
	if lang == "" {
		lang = os.Getenv("LC_MESSAGES")
	}
	if lang == "" {
		lang = os.Getenv("LANG")
	}
	ru := strings.HasPrefix(strings.ToLower(lang), "ru")
	page, msg := "home", ""
	confirm := false
	for {
		st, e := s.status()
		if e != nil {
			st.Active = "unknown"
			msg = e.Error()
		}
		render(tty, st, page, msg, color, config, ru)
		select {
		case <-tick.C:
		case <-eof:
			return nil
		case x := <-sig:
			if x != syscall.SIGWINCH {
				return nil
			}
		case k := <-keys:
			if confirm {
				confirm = false
				if k == 'y' {
					e = s.disconnect()
					msg = "Stop requested / Остановка запрошена"
					if e != nil {
						msg = e.Error()
					}
				} else if k == 'q' || k == 3 {
					return nil
				} else {
					msg = "Cancelled / Отменено"
				}
				continue
			}
			switch action(k) {
			case "quit":
				return nil
			case "connect":
				e = s.connect(config)
				msg = "Start requested / Запуск запрошен"
			case "reconnect":
				e = s.reconnect()
				msg = "Reconnect requested / Реконнект запрошен"
			case "disconnect":
				confirm = true
				e = nil
				msg = "Disconnect? [y] Yes / Да; any other key cancels"
			case "home", "profiles", "settings", "help":
				page = action(k)
				msg = ""
				e = nil
			default:
				e = nil
			}
			if e != nil {
				msg = e.Error()
			}
		}
	}
}

// Ignore CSI/SS3 sequences (arrows etc.) and bracketed paste, so an arrow or
// pasted profile cannot be interpreted as a connection command.
type keyDecoder struct {
	esc   int
	seq   string
	paste bool
}

func (d *keyDecoder) accept(b byte) bool {
	if d.esc == 0 {
		if b == 27 {
			d.esc = 1
			return false
		}
		return !d.paste
	}
	if d.esc == 1 {
		if b == '[' || b == 'O' {
			d.esc = 2
			d.seq = ""
		} else {
			d.esc = 0
		}
		return false
	}
	if b >= 0x40 && b <= 0x7e {
		if b == '~' && d.seq == "200" {
			d.paste = true
		}
		if b == '~' && d.seq == "201" {
			d.paste = false
		}
		d.esc = 0
		d.seq = ""
		return false
	}
	if len(d.seq) < 16 {
		d.seq += string(b)
	}
	return false
}
