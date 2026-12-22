# PadBOX

A free soundboard for Windows. Press a button (or a hotkey) and everyone in your Discord call, stream or game hears it, while your microphone keeps working.

**Languages:** English · [Português (Brasil)](README.pt-BR.md)

![PadBox main window](docs/screenshot-en.png)

## Features

- Sound buttons with your own name, color and emoji (all emojis, plus country flags).
- Global hotkeys, including the numpad and key combinations, that work while you are in a game.
- Drag a button onto another one to swap their places. Drop audio files on the window to add them.
- A waveform for each sound: drag the edges to trim where it starts and ends.
- Your microphone and your sounds are mixed into a virtual audio cable, so any program can use it as a microphone.
- A "Listen" switch to also hear the sounds on your own headphones, and a hotkey to stop everything.
- English and Portuguese (Brazil).

## Install

1. Download `PadBox-Setup-<version>.exe` from the **Releases** page and run it. Choose your language.
2. You need a virtual audio cable. PadBox works with [VB-CABLE](https://vb-audio.com/Cable/) (free, donationware). The installer explains how to get it and how to use it.
3. Open PadBox. In Discord, OBS or your game, choose **CABLE Output (VB-Audio Virtual Cable)** as your **microphone**.

Windows 10 / 11, 64-bit.

## Build from source

You need Python 3.10+ on Windows.

```bat
CONSTRUIR.bat
```

It creates a virtual environment, builds the app with PyInstaller and the installer with [Inno Setup](https://jrsoftware.org/isinfo.php) (installed through `winget` if missing). The result is `dist\PadBox-Setup-1.0.0.exe`.

To just run it from the code: double-click `INSTALAR.bat` once, then `PadBox.bat`.

The same build runs on GitHub Actions (`.github/workflows/build.yml`) when you push a tag like `v1.0.1`.

### Your support links

Open `assets/donate.json` to set the Ko-fi link (`intl_url`) and the Pix code shown on the support screen. Replace the Pix code if you fork the project.

## Support the project

PadBox is free and made by one person (who has cats). If it helps you, you can [buy me a coffee on Ko-fi](https://ko-fi.com/gaburkle). In Brazil, Pix works too: open the support screen with the cup button in the app.

## Credits and licenses

PadBox is released under the [MIT License](LICENSE). Third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Emoji images: [Twemoji](https://github.com/jdecked/twemoji), CC BY 4.0. Font: Anton, SIL Open Font License.

PadBox is an independent project and is not affiliated with VB-Audio.
