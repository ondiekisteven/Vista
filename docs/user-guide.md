# User Guide

## Open the app

Launch Vista and wait for the main library view to appear. The left side shows your available songs, while the right side previews the selected song and its slides.

---

## Search and select a song

Use the search box to filter the song list by title or lyrics. Click a song to view the slide preview.

---

## Present a song

Once a song is selected, send it to the output window so the congregation can see it. The preview updates as you move through the slides.

---

## Present an announcement

Open the **Announcements** tab on the left. Write a message and choose **Save** to add it to the recent list. Select a saved message to edit or reuse it, then choose **Present** to show it in the same output window used for songs. Turn on **Enable marquee for announcements** to scroll announcement text across the output.

---

## Control Vista from a second laptop

On the laptop connected to OBS, open **Settings** and enable **Allow a controller on the local network**. The page shows that laptop's network address and a pairing code for the current app session. Keep both laptops on the same local network.

On the second laptop, launch Vista normally, open **Settings**, and choose **Connect to another Vista output**. Enter the output laptop's address and pairing code in the dialog. The remote controller receives the output laptop's song library and saved announcements. Songs, slides, and announcements it presents appear in the output window on the OBS laptop. Developers can also launch the controller directly with `python src/run.py --remote`.

Only one remote controller can connect at a time. The host laptop continues to have its local controller. The pairing code changes each time the host app is restarted. Use a trusted private network and do not forward Vista's remote-control port to the internet. If the laptops cannot connect, check that the network allows devices to communicate and that the host firewall permits Vista on the local network.

---

## Move through slides

Use the following keys while the slide list has focus:

- Space or Page Down: next slide
- Backspace or Page Up: previous slide
- Home: go to the first slide
- End: go to the last slide

---

## Adjust the output look

Open the output settings to change the display size, background mode, and text size. This is useful when your projector, screen, or room lighting requires a stronger contrast.

---

## Keep it simple

Vista is meant to be reliable during a service. Keep your song library organized, test your output display beforehand, and use the preview window to verify the layout before going live.
