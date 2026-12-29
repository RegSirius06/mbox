# Traffic and billing periods

[Handbook](README.md) · [Русский](ru/PERIODS.md)

MBox 1.0.1 supports a lifetime cap or recurring billing periods. Upgrade Origin, mboxctl, the subscription service and the panel together. Existing users keep their current settings until you enable a schedule.

## One account

Open **Clients → ⋯ → Devices and traffic**. Save a 100 GB cap. In the separate schedule form select 30 days, individual timing, prepaid, automatic renewal and a balance of 3. The CLI sends both changes together.

```bash
sudo mboxctl user limits alice
sudo mboxctl user limits alice --gb 100 --period-days 30 --anchor 0 --billing paid --renewal auto --periods 3
sudo mboxctl user limits alice
```

100 GB is 100,000,000,000 bytes per period. The allowance covers both directions and all devices on this Origin. The meter counts logical payload, excluding carrier framing and retransmissions. Android counts at another boundary. Crash recovery may charge up to 65,535 reserved bytes. An oversized final chunk is refused as a unit and exhausts the quota.

After a refresh, Android shows the period end in the device time zone. It reflects the most recent subscription response.

## Rules

- Set 1 to 3650 fixed days of 86,400 seconds. An individual period starts at activation or manual reactivation. For a shared UTC grid use the same past Unix timestamp and duration for each account. The first partial window counts as one.
- The **absolute balance includes the active window**. To add two to three enter five. Leave the field empty to keep and convert existing credit. Zero stops service. Supply an initial balance when switching to paid. No money is collected.
- Auto continues free access indefinitely and spends only existing credit for paid access. Stop pauses at the next boundary and retains unused credits. Reactivate by entering a positive balance, or one for free access. Switching to free replaces paid credit.
- Exhaustion blocks data until rollover. No early renewal. The first operation after expiry settles elapsed windows including downtime, resets usage and checks access. Idle transports may stay open. New connections and subsequent payload are gated.
- Account expiry, disabling and device caps remain independent. Rotating the subscription link does not renew credit. Separate Origins have independent meters.
- `--gb 0` clears the byte cap and usage. `--reset-traffic` clears usage without renewing. `--period-days 0` removes scheduling and credit but preserves the cap and usage. This may reopen access. Enabling periods preserves existing usage.

## Migrate schedules

Use **Общие периоды** in the sidebar to preview the affected count or the CLI for a detailed list.

```bash
sudo mboxctl user periods --period-days 20
```

Only scheduled accounts participate. To synchronize, add the same past UTC Unix seconds as `--anchor` to both commands. Example on Linux — `date -u -d '2026-12-01 00:00' +%s`. Zero selects individual timing. Omit the flag to keep alignment. Review the list and set CONFIRM to the returned confirm value.

```bash
sudo mboxctl user periods --period-days 20 --apply "$CONFIRM"
```

The current cutoff and usage stay unchanged. Future credits equal prepaid future days divided by the new duration, rounded up. Four active credits at 30 days become one current plus five future at 20 days. Stopped accounts convert all unused credits. A changed shared grid aligns the first automatic renewal to the first grid boundary after at least one full new window. This can grant a one-time extension shorter than a period.

Writes are atomic per account. On failure or timeout, preview again and confirm the remaining changes. Avoid concurrent edits. Use the CLI for large groups.

## Rollback

Before enabling schedules, back up configuration, database and MBOX_ACCESS_DIR consistently and test recovery. Timed records use format 2. Older Origin versions refuse them on startup. A software-only rollback cannot restore access policies. Plan to restore matching data during maintenance and reconcile subsequent balance changes.
