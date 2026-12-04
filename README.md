# Desk Panel

A free, private Stream Deck-style panel: a phone app with big buttons that open and close apps on your Windows PC.

- `app/` - the Android app (built automatically by GitHub, see `.github/workflows/build.yml`)
- `pc/` - the program that runs on your PC

## PC side
1. Install Python from python.org (tick "Add python.exe to PATH").
2. Double-click `pc/Start Desk Panel.bat`. Allow it through the firewall on **Private** networks.
3. The window shows the PC address and PIN to type into the phone app.

## Changing buttons
Edit `pc/config.json`. Each button has:
- `name` - label on the button
- `icon` - an emoji
- `open` - what to start: a program path, a name like `chrome`, or a link like `whatsapp:`
- `process` - the program's name in Task Manager > Details (e.g. `chrome.exe`), used to show if it's running and to close it

Tap a button: opens the app if it's closed, closes it if it's open.

## Safety
- The phone app only has internet permission, nothing else.
- The PC program only answers on your home network, needs the PIN, and can only run the buttons in `config.json`.
