# Set Up Remote Control

Use one computer as the **host**. It runs Vista's Presentation Output window and, if needed, OBS Studio. A second computer acts as the **controller** and sends song slides and announcements to the host.

Both computers must run Vista and be connected to the same local network. An internet connection is not required.

## 1. Enable remote access on the host

On the host computer, open Vista **Settings** and enable **Listen for remote controllers**. Vista starts listening and shows the host's network addresses and pairing code.

![Enable remote access in Vista Settings](image-3.png)

Keep the pairing code private. If Vista lists several addresses, use the address for the network both computers share. The address normally includes port `8765`.

![Host addresses and pairing code](image-6.png)

The host remembers the listening preference between launches. The pairing code stays the same while listening is enabled and changes after remote listening has been off for three hours.

## 2. Connect from the controller computer

On the second computer, open Vista **Settings** and choose **Connect to another Vista output**. In the connection dialog, either scan for Vista outputs on the network and select the host, or enter the host's address manually. Enter the host's pairing code and connect.

![Connect to the host Vista computer](image-7.png)

After a successful connection, Vista opens the controller's **Connection** tab. The controller receives the host's song library and saved announcements. Selecting a slide or presenting an announcement sends it to the host's Presentation Output window.

![Connected remote controller](image-8.png)

On the host, the controller window displays a persistent connection banner with the controller computer's name and a red outline. The indicator remains visible while the host operator changes tabs and disappears when the controller disconnects.

![remote connected banner](image-9.png)


## Reconnect or change hosts

If the connection drops, open the controller's **Connection** tab and choose **Reconnect**. To connect to a different host, choose **Find or connect to another output**.

Only one remote controller can connect to a host at a time. The host operator can still use the local controller during a remote session.

## Troubleshooting

- Confirm that both computers are on the same network and can communicate with each other.
- If network discovery does not find the host, enter its address manually.
- If the connection fails, check that the host firewall allows Vista on the local network. Vista uses TCP port `8765` for control and UDP port `8766` for discovery.
- Confirm that the pairing code matches the one currently shown in the host's Settings.

Use remote control only on a trusted private network. Do not forward Vista's remote-control ports to the public internet.
