# Titus AppForge

**Desktop tool to turn any website (or local HTML/ZIP) into a real Android APK.**

Install Titus AppForge on your computer → enter a URL (or drop an HTML/ZIP) → set name, package ID, icon and colors → generate a signed Android APK that behaves like a normal app (Amazon, Google, LinkedIn style).

## Features (v1 target)

- **URL → APK** (main flow)
- Local **HTML file** or **ZIP folder** support
- Custom package name (required)
- App name, icon, theme / background color
- Dark / Light theme
- English + Malayalam UI
- Clean Windows installable (.exe + installer)
- Offline-capable generation (template patching style)

## Status

Scaffold created. Core APK engine + GUI under active development.

## Planned architecture

- Python + CustomTkinter (modern dark/light UI)
- Template APK patching engine (inspired by Wrappli / web2apk)
- Auto-fetch of site title, favicon and theme-color when possible
- Project history / recent apps
- Signed APK output ready for side-loading

## License

To be decided (likely GPL-3.0 to stay compatible with Wrappli inspiration, or MIT for wider use).

---

Part of the [Titus / josephithomas/jit](https://github.com/josephithomas/jit) tool collection.
