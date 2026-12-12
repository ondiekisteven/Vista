# Getting Started

## Requirements

- Windows 10 or newer
- OBS Studio, if you plan to capture Vista's output in a stream
- A second computer on the same local network, if you plan to use remote control

## Install Vista

1. [Download the latest Windows release](downloads.md).
2. Run the installer and follow the setup prompts.
3. Launch Vista from the Start menu or desktop shortcut.

## Select a song and present a slide

On first launch, Vista opens the **Songs** tab with the included Nyimbo za Kristo library. Search for a song, then select it to load its slides in the preview pane. Select a slide to display it in the separate Presentation Output window.

![Vista song library and slide preview](image.png)

![Selected slide in the preview and output windows](image-1.png)

Use **Single line** at the top right of the slide preview to ignore the slide's original line breaks and reflow its words to fill the output window. The resulting text can span several lines, using the largest font that fits. Leave it off to preserve the slide's line breaks. The setting is saved for your next session.

## Capture Vista in OBS Studio

1. In OBS Studio, open or create a scene.
2. Add a **Window Capture** source.
3. Select **[Vista.exe]: Presentation Output** as the window.
4. If the output is not visible, try another **Capture Method** in the source properties, then select **OK**.

When the output background is transparent, OBS can composite the lyrics over another source, such as a camera or background image.

![Vista presentation output over a background in OBS Studio](image-5.png)

## Choose an interface theme

Open **Settings** and select **Use dark theme** to switch between dark and light themes. Vista remembers your choice.

## Set up a remote controller

To control Vista from another computer, connect both computers to the same local network and follow the [Remote Control Setup](remote_control.md) guide. Internet access is not required for a local connection.
