# Tell Me Im Cute

Tell Me Im Cute is a desktop workspace for installing DTMIC firmware on the Baofeng DM-32UV. Open it in Chrome, Edge, or Chromium app mode. You can save firmware, back up your radio and restore a backup with the internet disconnected.

The app comes with Full and experimental P25 Phase 2 firmware from DTMIC release `v2026.12.17-a774b25a`. Choose the build from the flasher. **Check releases** looks for a newer published release on GitHub. The changelog shows DM-32UV changes and shared firmware code. **Prepare offline build** downloads and verifies the firmware and manifest. **Saved builds** gives you a separate download of each `.bin` and its matching manifest.

## Flashing and recovery

1. Confirm your hardware profile in the workspace. Use **RF-B** for model `DM32_NRFB_050_20260529`.
2. Choose **Back up radio** before installing, or use **Practice mode** to try the steps without a radio. Keep a copy of the original program memory, calibration and settings.
3. Open the offline flasher, follow its cable prompts and choose a saved firmware preset. The flasher gets the voice codec from the radio or a matching local manufacturer file.
4. Use **Restore radio** with the radio's own backup or matching stock firmware. For RF-B recovery use the exact NRFB 050 stock firmware if restoring from a manufacturer file.

The P25 Phase 2 preset is experimental. Read the upstream release notes for the hardware and calibration requirements before using its transmit features.

## Downloads

The [releases page](https://github.com/MoemenShahawy/Tell-Me-Im-Cute/releases) provides Windows setup and portable packages, Debian and RPM packages, an x86-64 AppImage and Flatpak, and a universal macOS DMG. Linux needs a Chromium-based browser with serial-device access. The Flatpak uses Freedesktop Platform 25.08. To run from source, use Python 3.10 or later and run `python launch.py`.

## Upstream and firmware source

The flasher is adapted from [DTMIC’s DM32 Web CPS & Flasher](https://github.com/donttellmeimcute/dm32-web-cps-flasher/tree/db9bba5dfa3827b07824b762a0fd985ff3f88a68), which is MIT-licensed and originally based on RadioFoundry. See [NOTICE](NOTICE) and the [upstream license texts](ui/site/licenses). The app and its packages include the upstream notices.

The bundled firmware is from [DTMIC release v2026.12.17-a774b25a](https://github.com/donttellmeimcute/DM32-nxdn-p25/releases/tag/v2026.12.17-a774b25a). The [exact corresponding source and build scripts](https://github.com/donttellmeimcute/DM32-nxdn-p25/tree/a774b25a2a80e3ec7b5f2c67862ce4c3dcbf7995) are available under GPL-3.0-or-later with the component notices in that repository.
