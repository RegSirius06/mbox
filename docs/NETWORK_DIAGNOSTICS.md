# Troubleshooting

[Handbook](README.md) · [Русский](ru/NETWORK_DIAGNOSTICS.md)

1. Check basic network availability. Note the time, timezone and app version.
2. For failed refreshes, ask the administrator to check account expiry, credits and device slots. Never post the link.
3. For a connected session without data, check the server cap, selected profile and exit.
4. Administrators can start with `sudo mboxctl doctor` and `sudo mboxctl user limits ID`. Substitute the account ID. Save sanitized results before making changes.
5. For wake issues note Active or Passive, sleep duration and network changes. Report security concerns privately.

## Testing Android wake recovery

Keep the profile, transport and network unchanged. Load a fresh page, unplug USB and power, and turn the screen off for about seven minutes. Immediately after unlocking, load a different page. Separately record the time to first useful data and the states of the home card and notification. Repeat three times. ADB can affect sleep behaviour.

In MBox choose Settings → Bug reporting → Export event logs. Copy the TXT file to a computer. Offline analysis requires Python 3.10+ with no additional packages. On Windows replace `python3` with `py -3`.

```sh
python3 tools/mbox-android-check.py --events "MBox-events.txt" --out wake.json
```

The default scope begins at the latest `VPN_START`, or the beginning of the available fragment if missing. `--all` includes previous starts. `screen_off_ms` measures screen-off time, `suspend_ms` estimates CPU suspend since the last verification, and `probe_to_verified_ms` measures time from wake probe request to verified logical reply. `next_path_event` can reflect a later path change. Only explicit wake probes contribute to `wake_summary`. Check `gaps`, `dropped` and unconfirmed probes. A logical reply cannot confirm page delivery.

Optionally, with the screen on and the MBox card open, use Android Platform-Tools and one authorized USB device. Supply the trusted signed APK for a SHA-256 comparison:

```sh
python3 tools/mbox-android-check.py --usb --apk "MBox.apk" --ui --watch 60 --out usb.json
```

The tool does not tap controls, change settings or upload reports. Share only reviewed JSON files. The original TXT includes device information.
