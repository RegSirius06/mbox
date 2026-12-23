# From an empty VPS to a connected phone

[Handbook](README.md) · [Русский](ru/FIRST_SERVER.md)

Use this path for a new Linux host. If you already run MBox, follow [Upgrade and restore](INSTALLER.md).

## Prepare the host

Have SSH access with administrative privileges, systemd, Git and a working private SOCKS5 exit. Prepare DNS for the HTTPS names you control, a TLS frontend and a reachable client entry point. A separate shared-hosting relay is optional. The installer checks dependencies and can help install them on Ubuntu or Debian. It cannot provision DNS, an external exit or hosting for you.

Select the same published [release](https://github.com/RegSirius06/mbox/releases) as your client. This example checks out the prerelease corresponding to this guide. Confirm the tag and revision against the release before running code as root.

```bash
git clone --branch v1.0.0-rc.3 --single-branch https://github.com/RegSirius06/mbox.git
cd mbox
git rev-parse HEAD
bash install.sh --check
```

## Install Origin

Run the following command in an interactive terminal. Each selection runs a separate action. Reopen the menu for the next action.

```bash
sudo bash install.sh
```

1. Choose **1** on an empty host. Review dependency prompts. At the site prompt, choose a theme, or enter `-1` for your own static files. Enter alone selects a random theme.
2. Supply the public HTTPS entry URL, then the Origin URL. The first is the client-facing address. The second points to your server. Record the first user ID (default `android-main`).
3. Review the proposed web integration and any optional relay deployment. Skip REG.RU if you do not use it. Check the generated settings against the TLS frontend. Keep the backup path private.
4. Verify that Origin and its SOCKS5 upstream are working. If the check fails, correct the reported problem before continuing.

```bash
sudo mboxctl config validate
sudo mboxctl doctor
sudo mboxctl origin caddy
```

The last command displays a configuration to review. Preserve existing routes. Configure the chosen entry point and test HTTPS or QUIC separately. See [operations](ORIGIN_OPERATIONS.md) and [optional REG.RU setup](REG_RU_SHARED_HOSTING.md).

## Issue a private subscription

1. Run the menu again and choose **2** to initialize the panel and its password. Then choose **3** to install the subscription service. Check `sudo mboxctl admin status`.
2. Follow [subscription routing](MBOX_SUBSCRIPTIONS.md) to expose only the necessary HTTPS path. Keep token URLs out of access logs and verify that an invalid token returns HTTP 404.
3. On **your computer**, replace `YOUR_VPS` and open the SSH tunnel with an account allowed to access the socket. Keep the terminal open.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@YOUR_VPS
```

Open `http://127.0.0.1:8765/` locally and sign in. SSH forwards this local port to the private Unix socket on the server. Keep the panel and SOCKS5 listener off the public Internet. Close the tunnel with Ctrl+C after signing out.

In **Clients**, find the initial user, verify the entry and explicit exit ID, then open **Subscription**. Deliver the link privately and [connect a phone](FIRST_CONNECTION.md). Confirm that an application can reach its destination through the expected exit.

[Panel](ADMIN.md) · [CLI reference](MBOXCTL_REFERENCE.md) · [All installer options](INSTALLER.md)
