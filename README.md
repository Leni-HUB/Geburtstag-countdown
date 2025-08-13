# Birthday Countdown

A simple PyQt5-based birthday countdown application.

## Features
- Countdown to next birthday
- Age calculation
- Customizable text color
- Light and dark theme support
- Simple and efficient interface

## Special Date Handling
For birthdays on February 29th (leap year), the application will use February 28th 
in non-leap years.

## Configuration
Settings are stored in:
- Windows: `%USERPROFILE%\.config\birthday_countdown\config.json`
- Linux: `~/.config/birthday_countdown/config.json`

Settings include:
- Birth date
- Text color
- Theme preference (light/dark)
- Display preferences (age visibility, target date visibility)
